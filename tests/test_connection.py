"""Connection assistance must use private agents and never invoke a model."""

import json
from types import SimpleNamespace

import pytest

from scpy_installer import connection
from scpy_installer import core
from scpy_installer.connectors import STATE_KIND


@pytest.fixture
def workspace(tmp_path):
    (tmp_path / core.MARKER).write_text(json.dumps({"kind": core.KIND, "id": "a" * 32, "root": str(tmp_path), "status": "ready"}))
    (tmp_path / "connectors").mkdir()
    (tmp_path / "connectors/state.json").write_text(json.dumps({"kind": STATE_KIND, "agents": ["codex"], "status": "ready"}))
    return tmp_path


def test_sign_in_uses_private_python_and_validated_connector(workspace):
    command = connection.login_command(workspace, "codex")
    assert command[0].startswith(str(workspace / "env"))
    assert command[1:] == [str(workspace / "start.py"), "--agent-login", "codex"]
    with pytest.raises(ValueError, match="Install this connector"):
        connection.login_command(workspace, "claude")


def test_linux_terminal_keeps_paths_as_separate_arguments():
    command = ["/a path/python", "/a path/start.py", "--agent-login", "codex"]
    result, kwargs = connection.terminal_command(command, system="linux", which=lambda name: "/bin/terminal" if name == "gnome-terminal" else None)
    assert result == ["/bin/terminal", "--", *command]
    assert kwargs == {}


def test_no_terminal_explains_manual_fallback():
    with pytest.raises(RuntimeError, match="JupyterLab terminal"):
        connection.terminal_command([], system="linux", which=lambda name: None)


def test_macos_shell_command_is_quoted_inside_applescript():
    result, _ = connection.terminal_command(["/a path/python", "/x/it's a file.py"], system="darwin")
    assert result[0:2] == ["osascript", "-e"]
    assert "tell application" in result[2]


def test_check_cannot_fall_back_to_host_agent(workspace, monkeypatch):
    monkeypatch.setattr(connection.shutil, "which", lambda *args, **kwargs: "/usr/bin/codex")
    monkeypatch.setattr(connection.subprocess, "run", lambda *args, **kwargs: pytest.fail("Must not execute host agent"))
    assert "missing" in connection.check_connector(workspace, "codex")


def test_local_check_discards_output_and_does_not_claim_authenticated(workspace, monkeypatch):
    monkeypatch.setattr(connection.shutil, "which", lambda *args, **kwargs: str(workspace / "connectors/bin/codex"))
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        assert kwargs["stdout"] == connection.subprocess.DEVNULL
        assert kwargs["stderr"] == connection.subprocess.DEVNULL
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(connection.subprocess, "run", run)
    result = connection.check_connector(workspace, "codex")
    assert calls == [[str(workspace / "connectors/bin/codex"), "--version"]]
    assert "Account access is not verified" in result
