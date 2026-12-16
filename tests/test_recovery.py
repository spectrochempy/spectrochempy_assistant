"""Restore software at its original path, preserving user content and compensating failure."""

import hashlib
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from scpy_installer import core, management, recovery


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    root = tmp_path / "workspace-root"
    root.mkdir()
    (root / core.MARKER).write_text(json.dumps({"kind": core.KIND, "id": "a" * 32, "root": str(root), "status": "ready"}))
    for folder in ("env", "connectors", "config/jupyter", "workspace", "logs"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    (root / "env/version").write_text("old")
    (root / "connectors/state.json").write_text("old-agent")
    (root / "config/jupyter/jupyter_server_config.py").write_text("old-config")
    (root / "workspace/user.ipynb").write_text("unique notebook")
    monkeypatch.setattr("scpy_installer.restart.running_servers", lambda root: [])
    monkeypatch.setattr("scpy_installer.restart.wait_for_workspace_python", lambda root: None, raising=False)
    return root


def test_restore_reverts_software_but_keeps_latest_notebook(workspace):
    identifier = recovery.create_snapshot(workspace, "Before plugin update")
    (workspace / "env/version").write_text("new")
    (workspace / "connectors/state.json").write_text("updated agent")
    (workspace / "workspace/user.ipynb").write_text("latest notebook edits")
    recovery.restore_snapshot(workspace, identifier, verify=lambda root: None)
    assert (workspace / "env/version").read_text() == "old"
    assert (workspace / "connectors/state.json").read_text() == "old-agent"
    assert (workspace / "workspace/user.ipynb").read_text() == "latest notebook edits"
    assert recovery.list_snapshots(workspace)[0]["id"] == identifier
    assert (workspace / "config/jupyter/jupyter_server_config.py").read_text() == "old-config"


def test_failed_restore_returns_to_current_software(workspace):
    identifier = recovery.create_snapshot(workspace, "Before update")
    (workspace / "env/version").write_text("new")

    def fail(root):
        raise RuntimeError("import failed")

    with pytest.raises(RuntimeError, match="import failed"):
        recovery.restore_snapshot(workspace, identifier, verify=fail)
    assert (workspace / "env/version").read_text() == "new"
    assert not (workspace / ".connectors-install.lock").exists()


def test_modified_snapshot_is_rejected_before_touching_current_environment(workspace):
    identifier = recovery.create_snapshot(workspace, "Before update")
    (workspace / "backups" / identifier / "software/env/version").write_text("corrupt")
    (workspace / "env/version").write_text("current")
    with pytest.raises(ValueError, match="integrity"):
        recovery.restore_snapshot(workspace, identifier)
    assert (workspace / "env/version").read_text() == "current"


def test_running_jupyter_prevents_restore(workspace, monkeypatch):
    identifier = recovery.create_snapshot(workspace, "Before update")
    monkeypatch.setattr("scpy_installer.restart.running_servers", lambda root: [{"port": 8915}])
    with pytest.raises(ValueError, match="Stop JupyterLab"):
        recovery.restore_snapshot(workspace, identifier)


def test_concurrent_operation_prevents_restore(workspace):
    identifier = recovery.create_snapshot(workspace, "Before update")
    (workspace / ".connectors-install.lock").mkdir()
    with pytest.raises(ValueError, match="already running"):
        recovery.restore_snapshot(workspace, identifier)


def test_snapshot_never_follows_software_root_symlink(workspace, tmp_path):
    shutil.rmtree(workspace / "connectors")
    try:
        (workspace / "connectors").symlink_to(tmp_path, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Directory symlinks unavailable ({getattr(exc, 'winerror', None)})")
    with pytest.raises(ValueError, match="symbolic link"):
        recovery.create_snapshot(workspace, "Before update")
    assert recovery.list_snapshots(workspace) == []


@pytest.mark.parametrize("identifier", ["../outside", ".pending", "/absolute", "unknown"])
def test_only_known_workspace_snapshots_can_be_restored(workspace, identifier):
    with pytest.raises(ValueError):
        recovery.restore_snapshot(workspace, identifier)


def test_snapshot_refuses_insufficient_space_before_copy(workspace, monkeypatch):
    monkeypatch.setattr(recovery.shutil, "disk_usage", lambda root: SimpleNamespace(free=0))
    with pytest.raises(OSError, match="disk space"):
        recovery.create_snapshot(workspace, "Before update")
    assert recovery.list_snapshots(workspace) == []


def test_restore_keeps_jupyter_user_settings_created_after_update(workspace):
    settings = workspace / "config/jupyter/lab/user-settings/provider.json"
    settings.parent.mkdir(parents=True)
    settings.write_text("old account setting")
    identifier = recovery.create_snapshot(workspace, "Before update")
    settings.write_text("new account setting")
    recovery.restore_snapshot(workspace, identifier, verify=lambda root: None)
    assert settings.read_text() == "new account setting"


@pytest.mark.parametrize("action", ["update", "uninstall"])
def test_failed_extension_change_restores_under_same_lock(workspace, monkeypatch, action):
    inventory = {"plugins": [{"id": "demo", "version": "1.0", "source": "PyPI", "dependents": []}], "packages": []}
    (workspace / "checks").mkdir()
    monkeypatch.setattr(management, "inspect_extensions", lambda *args, **kwargs: inventory)
    lock = workspace / recovery.LOCK
    verified = []

    class Runner:
        def run_command(self, command, env):
            if "--dry-run" in command:
                assert not (lock / recovery.JOURNAL).exists()
                return
            assert (lock / recovery.JOURNAL).is_file()
            (workspace / "env/version").write_text("partially updated")
            raise RuntimeError("extension change failed")

    def verify(root, emit, uv):
        assert (lock / recovery.JOURNAL).is_file()
        assert (root / "env/version").read_text() == "old"
        verified.append(root)

    monkeypatch.setattr(management, "CommandRunner", lambda *args, **kwargs: Runner())
    monkeypatch.setattr(recovery, "_verify_restored", verify)
    with pytest.raises(RuntimeError, match="extension change failed"):
        management.manage_extension(workspace, "plugins", "demo", action, uv="/not-executed")
    assert verified == [workspace]
    assert recovery.list_snapshots(workspace)
    assert (workspace / "env/version").read_text() == "old"
    assert not lock.exists()


def test_cleanup_failure_preserves_snapshot_error(workspace, monkeypatch):
    def fail_copy(*args):
        raise OSError("primary copy failure")

    def fail_cleanup(*args, **kwargs):
        raise OSError("secondary cleanup failure")

    monkeypatch.setattr(recovery, "_copy", fail_copy)
    monkeypatch.setattr(recovery.shutil, "rmtree", fail_cleanup)
    with pytest.raises(OSError, match="primary copy failure"):
        recovery.create_snapshot(workspace, "Before update")
    assert (workspace / "env/version").read_text() == "old"


def test_invalid_component_parent_is_rejected(workspace):
    other = workspace / "workspace"
    (other / "config.json").write_text("outside")
    try:
        (workspace / "local-ai").symlink_to(other, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Directory symlinks unavailable ({getattr(exc, 'winerror', None)})")
    with pytest.raises(ValueError, match="symbolic link"):
        recovery.create_snapshot(workspace, "Before update")
    assert (other / "config.json").read_text() == "outside"


def test_prepared_copy_is_verified_before_any_rename(workspace, monkeypatch):
    identifier = recovery.create_snapshot(workspace, "Before update")
    (workspace / "env/version").write_text("current")
    copy = recovery._copy

    def corrupt(source, target, *args):
        copy(source, target, *args)
        if source.name == "env":
            (target / "version").write_text("corrupt")

    monkeypatch.setattr(recovery, "_copy", corrupt)
    with pytest.raises(ValueError, match="integrity"):
        recovery.restore_snapshot(workspace, identifier, verify=lambda root: pytest.fail("Must fail before activation"))
    assert (workspace / "env/version").read_text() == "current"
    assert not (workspace / ".connectors-install.lock").exists()


def test_restore_preserves_primary_error_and_releases_lock_after_cleanup_failure(workspace, monkeypatch):
    identifier = recovery.create_snapshot(workspace, "Before update")
    (workspace / "env/version").write_text("current")

    def fail_verify(root):
        raise RuntimeError("primary verification failure")

    def fail_cleanup(*args, **kwargs):
        raise OSError("secondary cleanup failure")

    monkeypatch.setattr(recovery.shutil, "rmtree", fail_cleanup)
    with pytest.raises(RuntimeError, match="primary verification failure"):
        recovery.restore_snapshot(workspace, identifier, verify=fail_verify)
    assert (workspace / "env/version").read_text() == "current"
    assert not (workspace / ".connectors-install.lock").exists()


def test_existing_v1_manifest_without_directories_can_restore(workspace):
    identifier = recovery.create_snapshot(workspace, "Legacy")
    manifest = workspace / "backups" / identifier / "snapshot.json"
    data = json.loads(manifest.read_text())
    del data["directories"]
    manifest.write_text(json.dumps(data))
    recovery.restore_snapshot(workspace, identifier, verify=lambda root: None)


@pytest.mark.parametrize("changes", [
    {"components": ["env", "../../../../user-data"]},
    {"components": ["env", core.MARKER, core.MARKER]},
    {"components": [None]},
    {"workspace_id": "b" * 32},
    {"files": []},
    {"id": "../outside"},
])
def test_malformed_snapshot_stays_inactive(workspace, changes):
    identifier = recovery.create_snapshot(workspace, "Before update")
    manifest = workspace / "backups" / identifier / "snapshot.json"
    data = json.loads(manifest.read_text())
    manifest.write_text(json.dumps({**data, **changes}))
    (workspace / "env/version").write_bytes(b"current")
    with pytest.raises(ValueError):
        recovery.restore_snapshot(workspace, identifier, verify=lambda root: pytest.fail("Unsafe restore"))
    assert (workspace / "env/version").read_bytes() == b"current"


@pytest.mark.parametrize("step", ["copy", "hash", "manifest", "mutation"])
def test_failed_snapshot_never_replaces_active_software(workspace, monkeypatch, step):
    import errno

    before = (workspace / core.MARKER).read_bytes()

    def fail(*args):
        raise OSError(errno.ENOSPC, "disk full")

    if step == "mutation":
        copy = recovery._copy

        def edit(*args):
            copy(*args)
            (workspace / "env/version").write_bytes(b"concurrent edit")

        monkeypatch.setattr(recovery, "_copy", edit)
        expected = pytest.raises(RuntimeError, match="Software changed")
    else:
        if step == "copy":
            monkeypatch.setattr(recovery.fs, "copy_file", fail)
        else:
            monkeypatch.setattr(recovery, {"hash": "_digest", "manifest": "_write_json"}[step], fail)
        expected = pytest.raises(OSError)
    with expected:
        recovery.create_snapshot(workspace, "Before update")
    assert recovery.list_snapshots(workspace) == []
    assert (workspace / core.MARKER).read_bytes() == before
    assert (workspace / "env/version").read_bytes() == (b"concurrent edit" if step == "mutation" else b"old")


@pytest.mark.parametrize("direction", ["save", "activate"])
@pytest.mark.parametrize("component", recovery.COMPONENTS)
def test_failure_at_each_component_rename_returns_current_software(workspace, monkeypatch, component, direction):
    for name in recovery.COMPONENTS:
        path = workspace / name
        if name in recovery.TREE_COMPONENTS:
            path.mkdir(parents=True, exist_ok=True)
            path /= "test-file"
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"snapshot value")
    identifier = recovery.create_snapshot(workspace, "Before update")
    (workspace / "env/version").write_bytes(b"current")
    rename = recovery.fs.rename
    target = workspace / component

    def fail(source, destination):
        if direction == "save" and source == target or direction == "activate" and destination == target and "p" in source.relative_to(workspace).parts:
            raise OSError("injected component rename error")
        rename(source, destination)

    monkeypatch.setattr(recovery.fs, "rename", fail)
    with pytest.raises(OSError, match="injected"):
        recovery.restore_snapshot(workspace, identifier, verify=lambda root: pytest.fail("Activation failed"))
    assert (workspace / "env/version").read_bytes() == b"current"
    assert not (workspace / recovery.LOCK).exists()


def test_failed_rollback_retains_snapshot_and_blocks_mutation(workspace, monkeypatch):
    identifier = recovery.create_snapshot(workspace, "Before update")
    (workspace / "env/version").write_bytes(b"current")
    rename = recovery.fs.rename

    def fail(source, destination):
        if "c" in source.relative_to(workspace).parts and destination == workspace / "env":
            raise OSError("injected rollback failure")
        rename(source, destination)

    def verify(root):
        raise RuntimeError("primary verification failure")

    monkeypatch.setattr(recovery.fs, "rename", fail)
    with pytest.raises(recovery.RecoveryRequired) as caught:
        recovery.restore_snapshot(workspace, identifier, verify=verify)
    assert "primary verification failure" in str(caught.value.__cause__)
    with pytest.raises(recovery.RecoveryRequired):
        recovery.take_lock(workspace)
    journal = json.loads((workspace / recovery.LOCK / recovery.JOURNAL).read_text())
    assert (workspace / "backups" / identifier / "software/env/version").read_bytes() == b"old"
    assert (workspace / "backups" / journal["staging"] / "c/env/version").read_bytes() == b"current"


@pytest.mark.parametrize("phase", ["prepared", "journal", "current-moved", "replacement", "verified", "rollback"])
def test_abrupt_exit_leaves_a_verified_copy_and_blocks_unsafe_changes(workspace, phase):
    import os
    import subprocess
    import sys

    identifier = recovery.create_snapshot(workspace, "Before update")
    (workspace / "env/version").write_bytes(b"current")
    script = """
import os
import sys
from pathlib import Path
from scpy_installer import recovery, restart

root, identifier, phase = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
restart.wait_for_workspace_python = lambda root: None
begin = recovery.begin_recovery
rename = recovery.fs.rename
finish = recovery.finish_recovery

def begin_recovery(*args, **kwargs):
    if phase == "prepared":
        os._exit(79)
    begin(*args, **kwargs)
    if phase == "journal":
        os._exit(79)

def rename_entry(source, target):
    rename(source, target)
    if phase == "current-moved" and source == root / "env":
        os._exit(79)
    if phase == "replacement" and target == root / "env":
        os._exit(79)
    if phase == "rollback" and target == root / "env" and "c" in source.relative_to(root).parts:
        os._exit(79)

def finish_recovery(*args):
    if phase == "verified":
        os._exit(79)
    finish(*args)

recovery.begin_recovery = begin_recovery
recovery.fs.rename = rename_entry
recovery.finish_recovery = finish_recovery
def verify(root):
    if phase == "rollback":
        raise RuntimeError("force compensating rollback")

recovery.restore_snapshot(root, identifier, verify=verify)
"""
    source = str(core.ASSETS.parent.parent)
    result = subprocess.run(
        [sys.executable, "-c", script, str(workspace), identifier, phase],
        env={**os.environ, "PYTHONPATH": source}, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 79, result.stderr
    assert (workspace / "backups" / identifier / "software/env/version").read_bytes() == b"old"
    if phase == "prepared":
        assert (workspace / "env/version").read_bytes() == b"current"
        with pytest.raises(ValueError, match="interrupted"):
            recovery.take_lock(workspace)
    else:
        with pytest.raises(recovery.RecoveryRequired):
            recovery.check_recovery(workspace)
        with pytest.raises(recovery.RecoveryRequired):
            recovery.take_lock(workspace)


def test_filesystem_diagnostics_do_not_log_paths_or_exception_payloads(workspace):
    from scpy_installer.desktop_diagnostics import settings_error

    original = OSError("https://example.test/secret?token=private")
    original.winerror = 32
    error = recovery.fs.FilesystemError("copy a software file", original, (workspace / "private user file",))
    error.__cause__ = original
    message, detail = settings_error(error)
    assert "Close programs" in message
    assert "winerror=32" in detail and "path lengths=" in detail and "copy a software file" in detail
    assert "private" not in detail and "example.test" not in detail


def test_restore_preserves_user_bytes_in_studies_data_and_account_stores(workspace):
    user_files = {
        "workspace/user.ipynb": b"notebook\x00\n",
        "workspace/studies/experiment/study.json": b"study\n",
        "workspace/studies/experiment/raw.fid": bytes(range(255)),
        "config/jupyter/lab/user-settings/provider.json": b"lab-settings",
        "local-ai/account-store/token.json": b"synthetic-token",
    }
    for name in user_files:
        path = workspace / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"before snapshot")
    identifier = recovery.create_snapshot(workspace, "Before update")
    for name, value in user_files.items():
        (workspace / name).write_bytes(value)
    recovery.restore_snapshot(workspace, identifier, verify=lambda root: None)
    assert {name: (workspace / name).read_bytes() for name in user_files} == user_files


def test_unknown_reparse_point_in_component_is_rejected(workspace, monkeypatch):
    reparse = workspace / "env/mount"
    reparse.mkdir()
    original = recovery.fs.entry

    def entry(path):
        return ("reparse point", None) if path == reparse else original(path)

    monkeypatch.setattr(recovery.fs, "entry", entry)
    with pytest.raises(ValueError, match="unsupported reparse point"):
        recovery.create_snapshot(workspace, "Unexpected entry")


def test_snapshot_detects_copy_corruption_separately_from_source_mutation(workspace, monkeypatch):
    copy = recovery._copy

    def corrupt(source, target, *args):
        copy(source, target, *args)
        if source.name == "env":
            (target / "version").write_bytes(b"corrupt")

    monkeypatch.setattr(recovery, "_copy", corrupt)
    with pytest.raises(ValueError, match="copy failed integrity verification"):
        recovery.create_snapshot(workspace, "Before update")
    assert recovery.list_snapshots(workspace) == []
    assert (workspace / "env/version").read_bytes() == b"old"


@pytest.mark.parametrize("direction", ["save", "activate"])
@pytest.mark.parametrize("component", ["env", core.MARKER])
def test_interrupt_after_successful_rename_reconciles_disk(workspace, monkeypatch, component, direction):
    identifier = recovery.create_snapshot(workspace, "Before update")
    (workspace / "env/version").write_bytes(b"current")
    marker_before = (workspace / core.MARKER).read_bytes()
    target = workspace / component
    rename = recovery.fs.rename
    interrupted = False

    def interrupt_after_move(source, destination):
        nonlocal interrupted
        rename(source, destination)
        selected_move = source == target if direction == "save" else destination == target
        if selected_move and not interrupted:
            interrupted = True
            raise KeyboardInterrupt

    monkeypatch.setattr(recovery.fs, "rename", interrupt_after_move)
    with pytest.raises(KeyboardInterrupt):
        recovery.restore_snapshot(workspace, identifier, verify=lambda root: pytest.fail("Must stop after interruption"))
    assert interrupted
    assert (workspace / "env/version").read_bytes() == b"current"
    assert (workspace / core.MARKER).read_bytes() == marker_before
    assert not (workspace / recovery.LOCK).exists()


def test_committed_restore_remains_successful_when_staging_cleanup_fails(workspace, monkeypatch, capsys):
    identifier = recovery.create_snapshot(workspace, "Before update")
    (workspace / "env/version").write_bytes(b"current")

    def fail(_path):
        raise OSError("injected cleanup error")

    monkeypatch.setattr(recovery.fs, "remove_tree", fail)
    recovery.restore_snapshot(workspace, identifier, verify=lambda root: None)
    assert (workspace / "env/version").read_bytes() == b"old"
    assert not (workspace / recovery.LOCK).exists()
    assert "staging cleanup could not finish" in capsys.readouterr().err


def test_restore_reports_recovery_when_current_marker_was_moved(workspace):
    identifier = recovery.create_snapshot(workspace, "Before update")
    lock = recovery.take_lock(workspace)
    recovery.begin_recovery(lock, identifier, "restore")
    (workspace / core.MARKER).unlink()
    with pytest.raises(recovery.RecoveryRequired):
        recovery.restore_snapshot(workspace, identifier)


@pytest.mark.parametrize("legacy", [b"# older bundled launcher\n", b"# locally customized launcher\n", None])
def test_restored_legacy_launcher_is_guarded_without_editing_snapshot(workspace, legacy):
    manifest = workspace / core.MARKER
    manifest.write_text(json.dumps({**json.loads(manifest.read_text()), "profile": {}}))
    launcher = workspace / "start.py"
    from scpy_installer import launcher as bundled

    current = Path(bundled.__file__).read_bytes()
    launcher.write_bytes(current)
    identifier = recovery.create_snapshot(workspace, "Legacy fixture")
    saved = workspace / "backups" / identifier
    saved_launcher = saved / "software/start.py"
    snapshot = saved / "snapshot.json"
    data = json.loads(snapshot.read_text())
    if legacy is None:
        saved_launcher.unlink()
        data["components"].remove("start.py")
        del data["files"]["start.py"]
    else:
        saved_launcher.write_bytes(legacy)
        data["files"]["start.py"]["sha256"] = hashlib.sha256(legacy).hexdigest()
    snapshot.write_text(json.dumps(data))
    recovery.restore_snapshot(workspace, identifier, verify=lambda root: None)
    assert launcher.read_bytes() == current
    if legacy is None:
        assert not saved_launcher.exists()
    else:
        assert saved_launcher.read_bytes() == legacy


def test_cli_launch_reports_recovery_when_current_marker_was_moved(workspace, monkeypatch, capsys):
    import sys

    from scpy_installer import app

    lock = recovery.take_lock(workspace)
    recovery.begin_recovery(lock, "test", "restore")
    (workspace / core.MARKER).unlink()
    monkeypatch.setattr(sys, "argv", ["spectrochempy-setup", "--launch", str(workspace)])
    assert app.main() == 1
    assert "Software recovery is incomplete" in capsys.readouterr().err


def test_offline_restore_repairs_missing_installed_launcher(workspace):
    from scpy_installer import launcher as bundled

    manifest = workspace / core.MARKER
    manifest.write_text(json.dumps({**json.loads(manifest.read_text()), "profile": {}}))
    start = workspace / "start.py"
    source = Path(bundled.__file__).read_bytes()
    start.write_bytes(source)
    identifier = recovery.create_snapshot(workspace, "Before launcher removal")
    start.unlink()
    with pytest.raises(ValueError, match="launcher is missing"):
        recovery.create_snapshot(workspace, "Missing launcher")
    recovery.restore_snapshot(workspace, identifier, verify=lambda root: None)
    assert start.read_bytes() == source


def test_offline_v1_restore_accepts_known_active_legacy_launcher(workspace, monkeypatch):
    from scpy_installer import launcher as bundled

    manifest = workspace / core.MARKER
    manifest.write_text(json.dumps({**json.loads(manifest.read_text()), "profile": {}}))
    start = workspace / "start.py"
    current = Path(bundled.__file__).read_bytes()
    legacy = b"# historical launcher retained for recovery"
    backup_name = "start.py.before-recovery-lock"
    start.write_bytes(current)
    identifier = recovery.create_snapshot(workspace, "Historical snapshot")
    folder = workspace / "backups" / identifier
    (folder / "software/start.py").write_bytes(legacy)
    snapshot = folder / "snapshot.json"
    data = json.loads(snapshot.read_text())
    del data["directories"]
    data["files"]["start.py"]["sha256"] = hashlib.sha256(legacy).hexdigest()
    snapshot.write_text(json.dumps(data))
    monkeypatch.setitem(core.LEGACY_LAUNCHERS, hashlib.sha256(legacy).hexdigest(), backup_name)
    start.write_bytes(legacy)
    (workspace / "env/version").write_bytes(b"broken")
    (workspace / "workspace/user.ipynb").write_bytes(b"user edits")
    quiescence = []

    def check(_root):
        quiescence.append(start.read_bytes())

    monkeypatch.setattr("scpy_installer.restart.wait_for_workspace_python", check)
    recovery.restore_snapshot(workspace, identifier, verify=lambda root: None)
    assert quiescence == [legacy, current]
    assert (workspace / backup_name).read_bytes() == legacy
    assert (folder / "software/start.py").read_bytes() == legacy
    assert start.read_bytes() == current
    assert (workspace / "env/version").read_bytes() == b"old"
    assert (workspace / "workspace/user.ipynb").read_bytes() == b"user edits"


@pytest.mark.parametrize("relative", [False, True])
@pytest.mark.parametrize("operation", ["restore", "snapshot"])
def test_migration_and_retry_refuse_pending_legacy_launch_without_runtime_record(workspace, monkeypatch, relative, operation):
    import os
    import subprocess
    import sys
    import time

    from scpy_installer import launcher as bundled
    from scpy_installer import restart

    if os.name == "nt":
        pytest.skip("Uses the POSIX process table to find a legacy launcher")
    manifest = workspace / core.MARKER
    manifest.write_text(json.dumps({**json.loads(manifest.read_text()), "profile": {}}))
    start = workspace / "start.py"
    start.write_bytes(Path(bundled.__file__).read_bytes())
    if relative:
        (workspace / "env/bin").mkdir()
        (workspace / "env/bin/python").symlink_to(sys.executable)
    identifier = recovery.create_snapshot(workspace, "Historical snapshot")
    old = b"""
from pathlib import Path
from time import sleep, monotonic
root = Path(__file__).parent
(root / 'legacy-starting').touch()
deadline = monotonic() + 15
while not (root / 'stop-legacy').exists() and monotonic() < deadline:
    sleep(0.05)
"""
    start.write_bytes(old)
    monkeypatch.setitem(core.LEGACY_LAUNCHERS, hashlib.sha256(old).hexdigest(), "start.py.before-recovery-lock")
    (workspace / "env/version").write_bytes(b"current")
    migrate = core.ensure_desktop_launcher
    processes = []

    def migrate_with_pending_launcher(root):
        command = ["env/bin/python", "start.py"] if relative else [sys.executable, root / "start.py"]
        process = subprocess.Popen(command, cwd=root)
        processes.append(process)
        deadline = time.monotonic() + 10
        while not (root / "legacy-starting").exists() and process.poll() is None and time.monotonic() < deadline:
            time.sleep(0.05)
        assert (root / "legacy-starting").exists()
        migrate(root)

    def verify_quiescence(root):
        if restart._posix_workspace_python(root):
            raise TimeoutError("Workspace Python is still running")

    monkeypatch.setattr(core, "ensure_desktop_launcher", migrate_with_pending_launcher)
    monkeypatch.setattr(restart, "wait_for_workspace_python", verify_quiescence)
    try:
        for attempt in range(2):
            with pytest.raises(TimeoutError, match="still running"):
                if operation == "snapshot":
                    recovery.create_snapshot(workspace, "Before update")
                else:
                    recovery.restore_snapshot(workspace, identifier, verify=lambda root: pytest.fail("Legacy launcher remains active"))
            assert (workspace / "env/version").read_bytes() == b"current"
            assert processes[0].poll() is None
            assert not (workspace / recovery.LOCK).exists()
    finally:
        (workspace / "stop-legacy").touch()
        for process in processes:
            process.wait(timeout=10)
    recovery.restore_snapshot(workspace, identifier, verify=lambda root: None)
    assert (workspace / "env/version").read_bytes() == b"old"


def test_restore_retains_damaged_environment_without_following_dangling_link(workspace):
    identifier = recovery.create_snapshot(workspace, "Before update")
    (workspace / "env/version").write_bytes(b"partial installation")
    try:
        (workspace / "env/dangling").symlink_to("missing")
    except OSError:
        pytest.skip("File symlinks are unavailable")
    recovery.restore_snapshot(workspace, identifier, verify=lambda root: None)
    assert (workspace / "env/version").read_bytes() == b"old"
    assert not (workspace / "env/dangling").is_symlink()
    retained, = (workspace / "backups").glob(".r-*/c/env")
    assert (retained / "version").read_bytes() == b"partial installation"
    assert (retained / "dangling").is_symlink()


def test_failed_plugin_install_restores_under_same_lock(workspace, monkeypatch):
    from scpy_installer import plugins

    (workspace / "checks").mkdir()
    lock = workspace / recovery.LOCK
    verified = []

    class Runner:
        def run_command(self, command, env, *, capture=False):
            if "list" in command:
                return "[]"
            if "--dry-run" in command:
                assert not (lock / recovery.JOURNAL).exists()
                return
            assert (lock / recovery.JOURNAL).is_file()
            (workspace / "env/version").write_bytes(b"interrupted installation")
            raise RuntimeError("installation failed")

    def verify(root, emit, uv):
        assert (lock / recovery.JOURNAL).is_file()
        assert (root / "env/version").read_bytes() == b"old"
        verified.append(root)

    monkeypatch.setattr(plugins, "CommandRunner", lambda *args, **kwargs: Runner())
    monkeypatch.setattr(recovery, "_verify_restored", verify)
    with pytest.raises(RuntimeError, match="installation failed"):
        plugins.install_plugins(workspace, ["iris"], uv="/not-executed")
    assert verified == [workspace]
    assert not lock.exists()


def test_public_inventory_does_not_start_python_during_recovery(workspace, monkeypatch):
    lock = recovery.take_lock(workspace)
    monkeypatch.setattr(management, "CommandRunner", lambda *args, **kwargs: pytest.fail("Started workspace Python"))
    with pytest.raises(ValueError, match="already running"):
        management.inspect_extensions(workspace)
    recovery.begin_recovery(lock, "test", "restore")
    with pytest.raises(recovery.RecoveryRequired):
        management.inspect_extensions(workspace)


def test_snapshot_migrates_known_launcher_before_first_study(workspace, monkeypatch):
    manifest = workspace / core.MARKER
    manifest.write_text(json.dumps({**json.loads(manifest.read_text()), "profile": {}}))
    start = workspace / "start.py"
    legacy = b"# previous official launcher\r\n"
    current = recovery._bundled_launcher_bytes()
    backup = workspace / "start.py.before-recovery-lock"
    monkeypatch.setitem(core.LEGACY_LAUNCHERS, hashlib.sha256(legacy.replace(b"\r\n", b"\n")).hexdigest(), backup.name)
    start.write_bytes(legacy)
    checks = []

    def check(root):
        assert (root / recovery.LOCK).is_dir()
        checks.append(start.read_bytes())

    monkeypatch.setattr("scpy_installer.restart.wait_for_workspace_python", check)
    identifier = recovery.create_snapshot(workspace, "Before scientific channel update")
    assert checks == [legacy, current]
    assert backup.read_bytes() == legacy
    assert start.read_bytes() == (workspace / "backups" / identifier / "software/start.py").read_bytes() == current
    assert (workspace / "workspace/user.ipynb").read_text() == "unique notebook"


def test_snapshot_rejects_custom_launcher(workspace):
    manifest = workspace / core.MARKER
    manifest.write_text(json.dumps({**json.loads(manifest.read_text()), "profile": {}}))
    start = workspace / "start.py"
    start.write_bytes(b"# custom")
    with pytest.raises(ValueError, match="customized"):
        recovery.create_snapshot(workspace, "Before update")
    assert start.read_bytes() == b"# custom"
    assert not (workspace / "backups").exists()
    assert not (workspace / recovery.LOCK).exists()
