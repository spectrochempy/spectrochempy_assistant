import importlib.util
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
    for relative in ("node_modules/electron/dist/electron", "build/out/main/labview/labview.js"):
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
