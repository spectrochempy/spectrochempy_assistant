"""Path normalization on every OS and filesystem tests on native Windows."""

import ctypes
import json
import os
import shutil
import stat
import subprocess
import sys
import threading
from contextlib import contextmanager
from ctypes import wintypes
from pathlib import Path

import pytest

from scpy_installer import core, recovery
from scpy_installer import recovery_fs as fs

native_windows = pytest.mark.skipif(sys.platform != "win32", reason="requires native Windows filesystem APIs")


@pytest.mark.parametrize(("path", "expected"), [
    (r"C:/Users/test/../name with spaces/é", r"\\?\C:\Users\name with spaces\é"),
    (r"\\server\share/a/../é", r"\\?\UNC\server\share\é"),
    (r"\\?\UNC\server\share\a\..\b", r"\\?\UNC\server\share\b"),
    (r"\\?\C:\a\..\b", r"\\?\C:\b"),
])
def test_windows_path_normalization(path, expected):
    assert fs.windows_path(path) == expected
    assert fs.windows_path(expected) == expected


@pytest.mark.parametrize("path", [r"C:relative", r"\rooted", "relative", r"\\.\PhysicalDrive0"])
def test_windows_device_or_relative_path_is_rejected(path):
    with pytest.raises(ValueError):
        fs.windows_path(path)


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    root = tmp_path / "Logiciel échantillon"
    (root / "env").mkdir(parents=True)
    (root / core.MARKER).write_text(json.dumps({
        "kind": core.KIND, "id": "a" * 32, "root": str(root), "status": "ready",
    }), encoding="utf-8")
    monkeypatch.setattr("scpy_installer.restart.wait_for_workspace_python", lambda root: None)
    yield root
    fs.remove_tree(root)


def _deep_file(root, minimum):
    parent = root / "env"
    while len(str(parent / "é.txt")) < minimum - 24:
        parent /= "dossier échantillon"
    return parent / ("é" * (minimum - len(str(parent)) - 5) + ".txt")


@native_windows
@pytest.mark.parametrize("source_length", [250, 320])
def test_native_long_paths(workspace, source_length, monkeypatch):
    source = _deep_file(workspace, source_length)
    fs.mkdir(source.parent, parents=True)
    fs.native_path(source).write_bytes(b"synthetic test")
    # Capture the result of the incident's unprefixed copytree separately. An
    # enabled policy plus a long-path-aware Python may allow it to succeed.
    legacy = workspace / "backups/.pending-20000101T000000Z-00000000/software/env"
    fs.mkdir(legacy.parent, parents=True)
    first_failure = []
    original = workspace / "env"

    def record(operation, func, *, target_only=False):
        def measured(path, *args, **kwargs):
            try:
                return func(path, *args, **kwargs)
            except OSError as exc:
                if not first_failure:
                    if target_only:
                        destination = Path(path)
                        before = original / destination.relative_to(legacy)
                    else:
                        before = Path(os.fsdecode(os.fspath(path)))
                        destination = legacy / before.relative_to(original)
                    first_failure.append((operation, before, destination, exc))
                raise
        return measured

    try:
        with monkeypatch.context() as trace:
            trace.setattr(os, "scandir", record("scandir", os.scandir))
            trace.setattr(os, "makedirs", record("makedirs", os.makedirs, target_only=True))
            shutil.copytree(original, legacy, symlinks=True, copy_function=record("copy2", shutil.copy2))
    except OSError as exc:
        if first_failure:
            operation, before, destination, error = first_failure[0]
            print(f"First legacy failure: {operation}, {type(error).__name__}, "
                  f"winerror={getattr(error, 'winerror', None)}, errno={error.errno}, "
                  f"source={len(str(before))}, destination={len(str(destination))}, {error}")
        print(f"Legacy copytree {type(exc).__name__}, winerror={getattr(exc, 'winerror', None)}, errno={exc.errno}")
        if isinstance(exc, shutil.Error):
            # shutil.Error flattens nested exceptions to strings.
            for src, dst, error in exc.args[0]:
                print(f"Legacy entry source={len(src)}, destination={len(dst)}, error={error}")
    else:
        print("Legacy copytree succeeded with this process and long-path policy.")
    finally:
        if fs.entry(legacy)[0] is not None:
            fs.remove_tree(legacy)
        fs.remove_tree(legacy.parent.parent)
    identifier = recovery.create_snapshot(workspace, "native Windows")
    snapshot = workspace / "backups" / identifier / "software" / source.relative_to(workspace)
    print(f"Source length={len(str(source))}, snapshot destination length={len(str(snapshot))}")
    assert len(str(source)) == source_length and len(str(snapshot)) > 260
    assert fs.native_path(snapshot).read_bytes() == b"synthetic test"
    fs.native_path(source).write_bytes(b"modified active file")
    recovery.restore_snapshot(workspace, identifier, verify=lambda root: None)
    assert fs.native_path(source).read_bytes() == b"synthetic test"


@contextmanager
def _exclusive_file(path):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    create.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes = [wintypes.HANDLE]
    close.restype = wintypes.BOOL
    handle = create(str(fs.native_path(path)), 0x80000000, 0, None, 3, 0x80, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield
    finally:
        close(handle)


@native_windows
def test_native_permanent_sharing_violation(workspace):
    path = workspace / "env/locked"
    path.write_bytes(b"synthetic data")
    with _exclusive_file(path), pytest.raises(fs.FilesystemError) as caught:
        recovery.create_snapshot(workspace, "Locked")
    assert caught.value.winerror == 32
    assert caught.value.operation in {"inspect an entry", "hash a software file"}
    assert caught.value.__cause__.winerror == 32
    print(caught.value.diagnostic())
    assert recovery.list_snapshots(workspace) == []


@native_windows
def test_native_transient_sharing_violation(workspace, monkeypatch):
    path = workspace / "env/locked"
    path.write_bytes(b"synthetic data")
    held = threading.Event()
    release = threading.Event()
    closed = threading.Event()

    def hold():
        with _exclusive_file(path):
            held.set()
            release.wait(5)
        closed.set()

    thread = threading.Thread(target=hold)
    thread.start()
    try:
        assert held.wait(5)

        def release_on_retry(_):
            release.set()
            assert closed.wait(5)

        monkeypatch.setattr(fs.time, "sleep", release_on_retry)
        assert recovery.create_snapshot(workspace, "Temporary lock")
        assert closed.is_set()
    finally:
        release.set()
        thread.join()


@native_windows
@pytest.mark.parametrize("target", ["internal", "external", "cycle", "store", "snapshot"])
def test_native_junctions_are_never_traversed(workspace, target):
    env = workspace / "env"
    outside = workspace / "user-data"
    outside.mkdir()
    (outside / "sentinel").write_bytes(b"unique")
    if target == "store":
        link = workspace / "backups"
    elif target == "snapshot":
        (workspace / "backups").mkdir()
        link = workspace / "backups/20000101T000000Z-00000000"
    else:
        link = env / "junction"
    destination = {"internal": env / "target", "cycle": env}.get(target, outside)
    if target == "internal":
        destination.mkdir()
    result = subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(destination)],
                            capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    print(f"NTFS junction creation succeeded ({target}).")
    try:
        if target == "snapshot":
            assert not recovery.list_snapshots(workspace)
            with pytest.raises(ValueError, match="junction"):
                recovery.restore_snapshot(workspace, link.name)
        else:
            with pytest.raises(ValueError, match="junction"):
                recovery.create_snapshot(workspace, "Reject junction")
        assert (outside / "sentinel").read_bytes() == b"unique"
    finally:
        link.rmdir()


@pytest.mark.parametrize("mode", ["relative", "absolute", "dangling"])
def test_file_symlinks(workspace, mode):
    source = workspace / "env/file"
    source.write_text("software", encoding="utf-8")
    link = source.with_name("link")
    target = {"absolute": source, "relative": "file", "dangling": "missing"}[mode]
    try:
        link.symlink_to(target)
    except OSError as exc:
        if getattr(exc, "winerror", None) == 1314:
            pytest.skip("NTFS symlinks unavailable (ERROR_PRIVILEGE_NOT_HELD)")
        raise
    print(f"Symbolic link creation succeeded ({mode}).")
    if mode == "relative":
        identifier = recovery.create_snapshot(workspace, "Relative symlink")
        assert (workspace / "backups" / identifier / "software/env/link").is_symlink()
        recovery.restore_snapshot(workspace, identifier, verify=lambda root: None)
        assert os.readlink(link) == "file"
    else:
        with pytest.raises(ValueError, match="symbolic link"):
            recovery.create_snapshot(workspace, "Unsafe symbolic link")


def test_hard_link_independence_and_empty_read_only_directory(workspace):
    source = workspace / "env/file"
    alias = source.with_name("alias")
    source.write_text("version 1", encoding="utf-8")
    os.link(source, alias)
    folder = source.with_name("empty ü")
    folder.mkdir()
    folder.chmod(stat.S_IREAD | stat.S_IEXEC)
    readonly = source.with_name("read-only")
    readonly.write_bytes(b"software")
    readonly.chmod(stat.S_IREAD)
    try:
        identifier = recovery.create_snapshot(workspace, "Independent copy")
        backup = workspace / "backups" / identifier / "software/env"
        assert not os.path.samefile(backup / source.name, source)
        assert not os.path.samefile(backup / source.name, backup / alias.name)
        assert (backup / folder.name).is_dir()
        source.write_text("version 2", encoding="utf-8")
        assert (backup / source.name).read_text(encoding="utf-8") == "version 1"
        assert (backup / alias.name).read_text(encoding="utf-8") == "version 1"
    finally:
        folder.chmod(stat.S_IREAD | stat.S_IWRITE | stat.S_IEXEC)
        readonly.chmod(stat.S_IWRITE)


@native_windows
def test_native_uv_environment_and_python_process_detection(workspace):

    from scpy_installer import restart
    from scpy_installer.launcher import python_path

    fs.remove_tree(workspace / "env")
    subprocess.run([core.uv_binary(), "--no-config", "venv", "--offline", "--python",
                    sys.executable, workspace / "env"], check=True)
    python = python_path(workspace)
    done = workspace / "leave-test"
    script = (
        "import sys, time; from pathlib import Path; "
        "done = Path(sys.argv[1]); deadline = time.monotonic() + 40\n"
        "while not done.exists() and time.monotonic() < deadline: time.sleep(0.05)"
    )
    child = subprocess.Popen([python, "-c", script, str(done)])
    unrelated = subprocess.Popen([sys.executable, "-c", script, str(workspace.parent / "leave-unrelated-test")])
    try:
        try:
            assert restart._windows_workspace_python(workspace)
        finally:
            # Let the redirector and its child exit normally.
            done.touch()
            child.wait(timeout=10)
        assert not restart._windows_workspace_python(workspace)
        assert unrelated.poll() is None
        identifier = recovery.create_snapshot(workspace, "Real uv environment")
        recovery.restore_snapshot(workspace, identifier, verify=lambda root: None)
        assert subprocess.run([python, "--version"], check=True).returncode == 0
    finally:
        if unrelated.poll() is None:
            unrelated.terminate()
            unrelated.wait(timeout=10)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX uv venv interpreter link layout")
def test_uv_style_interpreter_symlink_chain_can_be_restored(workspace):
    base = workspace / "python/bin/python3.13"
    base.parent.mkdir(parents=True)
    base.write_bytes(b"synthetic interpreter")
    venv_bin = workspace / "env/bin"
    venv_bin.mkdir()
    (venv_bin / "python").symlink_to(base)
    (venv_bin / "python3.13").symlink_to("python")
    identifier = recovery.create_snapshot(workspace, "POSIX uv links")
    recovery.restore_snapshot(workspace, identifier, verify=lambda root: None)
    assert (venv_bin / "python3.13").resolve() == base


@pytest.mark.parametrize(("code", "text"), [
    (5, "access permissions"),
    (32, "Close programs"),
    (33, "Close programs"),
    (112, "Free disk space"),
    (206, "too long"),
    (1314, "refused to create a symbolic link"),
])
def test_win32_errors_have_distinct_actionable_diagnostics(tmp_path, code, text):
    original = OSError("private file name")
    original.winerror = code
    error = fs.FilesystemError("copy a software file", original, (tmp_path, tmp_path / "dest"))
    assert text in str(error)
    assert error.winerror == code
    assert len(error.lengths) == 2


@native_windows
def test_legacy_launcher_migration_accepts_long_backup_path(tmp_path, monkeypatch):
    from scpy_installer import launcher

    root = tmp_path
    while len(str(root)) < 231:
        root /= "dossier échantillon"
    fs.mkdir(root, parents=True)
    try:
        legacy = b"# historical launcher"
        import hashlib

        name = "start.py.before-recovery-lock"
        monkeypatch.setitem(core.LEGACY_LAUNCHERS, hashlib.sha256(legacy).hexdigest(), name)
        fs.native_path(root / "start.py").write_bytes(legacy)
        core.ensure_desktop_launcher(root)
        assert len(str(root / name)) > 260
        assert fs.native_path(root / name).read_bytes() == legacy
        assert fs.native_path(root / "start.py").read_bytes() == Path(launcher.__file__).read_bytes()
    finally:
        fs.remove_tree(tmp_path)


@native_windows
@pytest.mark.parametrize(("name", "operation"), [
    (core.MARKER, "read the installation record"),
    ("start.py", "read the installed launcher"),
    ("logs/operation.log", "open the workspace operation log"),
])
def test_native_locked_launcher_marker_and_log_report_original_winerror(workspace, name, operation):
    from scpy_installer import launcher

    marker = workspace / core.MARKER
    record = json.loads(marker.read_text(encoding="utf-8"))
    record["profile"] = {}
    marker.write_text(json.dumps(record), encoding="utf-8")
    (workspace / "start.py").write_bytes(Path(launcher.__file__).read_bytes())
    (workspace / "logs").mkdir()
    (workspace / "logs/operation.log").touch()
    with _exclusive_file(workspace / name), pytest.raises(fs.FilesystemError) as caught:
        if name == "logs/operation.log":
            with recovery.open_operation_log(workspace, "operation.log"):
                pytest.fail("Exclusive handle should prevent opening the log")
        else:
            recovery.create_snapshot(workspace, "before update")
    assert caught.value.winerror == 32
    assert caught.value.operation == operation
    assert not (workspace / recovery.LOCK).exists()
