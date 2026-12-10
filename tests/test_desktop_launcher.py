import importlib.util
import os
import sys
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
    import subprocess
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
