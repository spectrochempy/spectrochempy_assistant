import importlib.util
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("disabled", [False, True])
def test_sandbox_is_disabled_only_by_explicit_option(tmp_path, monkeypatch, capsys, disabled):
    script = Path(__file__).resolve().parents[1] / "scripts" / "desktop.py"
    spec = importlib.util.spec_from_file_location("desktop_launcher", script)
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    source = tmp_path / "upstream"
    binary = "electron.exe" if os.name == "nt" else "electron"
    for relative in (f"node_modules/electron/dist/{binary}", "build/out/main/labview/labview.js"):
        target = source / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.touch()
    commands = []
    monkeypatch.setattr(launcher.sys, "platform", "linux")
    monkeypatch.setattr(launcher.subprocess, "check_output", lambda *a, **k: launcher.REVISION)
    monkeypatch.setattr(launcher.subprocess, "run", lambda command, **kw: commands.append(command) or SimpleNamespace(returncode=-5))
    monkeypatch.setattr(sys, "argv", [str(script), "start", "--upstream", str(source), *(["--no-sandbox"] if disabled else [])])
    assert launcher.main() == -5
    assert len(commands) == 1
    assert ("--no-sandbox" in commands[0]) is disabled
    assert commands[0][-1] == str(launcher.ROOT / "desktop")
    message = capsys.readouterr().err
    assert ("Testing mode" in message) is disabled
    assert ("If the error mentions chrome-sandbox" in message) is not disabled


@pytest.mark.parametrize("line_endings", [b"\n", b"\r\n"])
def test_known_installed_launcher_migrates_with_backup_and_accepts_desktop(tmp_path, line_endings):
    from scpy_installer import core
    current = Path(core.__file__).with_name("launcher.py").read_bytes()
    legacy = current.replace(b"\r\n", b"\n").replace(b'    parser.add_argument("--desktop", action="store_true")\n', b'').replace(
        b'        if args.desktop:\n            command.append("--LabApp.expose_app_in_browser=True")\n', b'')
    legacy = legacy.replace(b"\n", line_endings)
    launcher = tmp_path / "start.py"
    launcher.write_bytes(legacy)
    launcher.chmod(0o700)
    (tmp_path / "study.txt").write_text("preserve")
    core.ensure_desktop_launcher(tmp_path)
    assert launcher.read_bytes() == current
    assert (tmp_path / "start.py.before-desktop").read_bytes() == legacy
    if os.name != "nt":
        assert launcher.stat().st_mode & 0o777 == 0o700
    assert (tmp_path / "study.txt").read_text() == "preserve"
    result = subprocess.run([sys.executable, str(launcher), "--desktop", "--help"], capture_output=True, text=True, check=True)
    assert "--desktop" in result.stdout
    core.ensure_desktop_launcher(tmp_path)
    assert (tmp_path / "start.py.before-desktop").read_bytes() == legacy


@pytest.mark.parametrize("kind", ["custom", "linked", "conflicting-backup"])
def test_launcher_migration_preserves_unrecognized_or_conflicting_files(tmp_path, kind):
    from scpy_installer import core
    current = Path(core.__file__).with_name("launcher.py").read_bytes()
    legacy = current.replace(b"\r\n", b"\n").replace(b'    parser.add_argument("--desktop", action="store_true")\n', b'').replace(
        b'        if args.desktop:\n            command.append("--LabApp.expose_app_in_browser=True")\n', b'')
    launcher = tmp_path / "start.py"
    original = legacy + b"\n# local customization\n" if kind == "custom" else legacy
    if kind == "linked":
        target = tmp_path / "original.py"
        target.write_bytes(original)
        try:
            launcher.symlink_to(target)
        except OSError:
            pytest.skip("Symlinks not available on this platform")
    else:
        launcher.write_bytes(original)
    backup = tmp_path / "start.py.before-desktop"
    if kind == "conflicting-backup":
        backup.write_bytes(b"existing backup")
    with pytest.raises(core.DesktopCompatibilityError):
        core.ensure_desktop_launcher(tmp_path)
    assert launcher.read_bytes() == original
    if kind == "conflicting-backup":
        assert backup.read_bytes() == b"existing backup"
    else:
        assert not backup.exists()


def test_controller_cannot_start_or_upgrade_workspace_during_recovery(tmp_path, monkeypatch):
    from scpy_installer import core, recovery

    lock = recovery.take_lock(tmp_path)
    for name in ("ensure_desktop_launcher", "ensure_save_bridge"):
        monkeypatch.setattr(core, name, lambda root: pytest.fail("Launcher mutated software under another operation's lock"))
    monkeypatch.setattr(core.subprocess, "Popen", lambda *args, **kwargs: pytest.fail("Started JupyterLab during recovery"))
    with pytest.raises(ValueError, match="already running"):
        core.launch(tmp_path, desktop=True)
    recovery.release_lock(lock)


@pytest.mark.parametrize("journal", [False, True])
def test_installed_shortcut_target_honors_workspace_lock(tmp_path, journal):
    from scpy_installer import launcher, recovery

    installed = tmp_path / "start.py"
    installed.write_bytes(Path(launcher.__file__).read_bytes())
    lock = recovery.take_lock(tmp_path)
    if journal:
        recovery.begin_recovery(lock, "test", "restore")
    result = subprocess.run([sys.executable, installed, "--no-browser"], capture_output=True, text=True, timeout=10, check=False)
    assert result.returncode == 1
    assert ("Software recovery is incomplete" if journal else "already running") in result.stderr
    assert not (tmp_path / "config").exists()


def test_launcher_retains_operation_lock_until_server_is_discoverable(tmp_path, monkeypatch):
    from scpy_installer import launcher, recovery

    lock = launcher._startup_lock(tmp_path, wait=False)
    args = SimpleNamespace(check=False, no_browser=True, desktop=False, port=8890)

    def verify_start(root, process, started):
        with pytest.raises(ValueError, match="already running"):
            recovery.take_lock(root)

    def wait_for_exit():
        probe = recovery.take_lock(tmp_path)
        recovery.release_lock(probe)
        return 0

    monkeypatch.setattr(launcher, "wait_for_jupyter", verify_start)
    monkeypatch.setattr(launcher.subprocess, "Popen", lambda *args, **kwargs: SimpleNamespace(wait=wait_for_exit, poll=lambda: None))
    assert launcher._run_workspace(tmp_path, args, lock) == 0


def test_other_process_cannot_enter_while_shortcut_is_starting(tmp_path):
    from scpy_installer import launcher, recovery

    installed = tmp_path / "start.py"
    source = Path(launcher.__file__).read_text()
    # Pause the copied launcher at the Jupyter readiness check. The child
    # owns the real directory lock, independently of this test process.
    substitute = """

def wait_for_jupyter(root, process, started):
    (root / "starting").touch()
    deadline = time.monotonic() + 10
    while not (root / "allow-ready").exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    if not (root / "allow-ready").exists():
        raise TimeoutError("test timed out")

class FakeJupyter:
    def wait(self):
        return 0
    def poll(self):
        return None

subprocess.Popen = lambda *args, **kwargs: FakeJupyter()

"""
    installed.write_text(source.replace('if __name__ == "__main__":', substitute + 'if __name__ == "__main__":'), encoding="utf-8")
    (tmp_path / "workspace").mkdir()
    with subprocess.Popen([sys.executable, installed, "--no-browser"]) as launcher_process:
        try:
            deadline = time.monotonic() + 10
            while not (tmp_path / "starting").exists() and launcher_process.poll() is None and time.monotonic() < deadline:
                time.sleep(0.05)
            assert (tmp_path / "starting").exists()
            with pytest.raises(ValueError, match="already running"):
                recovery.take_lock(tmp_path)
        finally:
            (tmp_path / "allow-ready").touch()
        assert launcher_process.wait(timeout=10) == 0
    lock = recovery.take_lock(tmp_path)
    recovery.release_lock(lock)


def test_slow_launch_releases_lock_after_late_readiness(tmp_path, monkeypatch, capsys):
    from scpy_installer import launcher, recovery

    lock = recovery.take_lock(tmp_path)
    args = SimpleNamespace(check=False, no_browser=True, desktop=False, port=8890)
    probes = []

    def readiness(root, process, started):
        probes.append(lock.is_dir())
        if len(probes) == 1:
            raise TimeoutError("JupyterLab is still starting")

    def wait_for_exit():
        assert not lock.exists()
        return 0

    monkeypatch.setattr(launcher, "wait_for_jupyter", readiness)
    monkeypatch.setattr(launcher.subprocess, "Popen", lambda *args, **kwargs: SimpleNamespace(wait=wait_for_exit, poll=lambda: None))
    assert launcher._run_workspace(tmp_path, args, lock) == 0
    assert probes == [True, True]
    assert capsys.readouterr().err.count("JupyterLab is still starting") == 1


def test_injected_sharing_violation_during_startup_unlock_is_retried(tmp_path, monkeypatch):
    from scpy_installer import launcher, recovery

    lock = recovery.take_lock(tmp_path)
    rmdir = Path.rmdir
    attempts = []

    def sharing_violation(path):
        attempts.append(path)
        if len(attempts) == 1:
            error = PermissionError("test sharing violation")
            error.winerror = 32
            raise error
        return rmdir(path)

    monkeypatch.setattr(Path, "rmdir", sharing_violation)
    monkeypatch.setattr(launcher.time, "sleep", lambda delay: None)
    launcher._release_startup_lock(lock)
    assert attempts == [lock, lock]
    assert not lock.exists()
