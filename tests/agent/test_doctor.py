import asyncio
import json
import os
import sys
from pathlib import Path

import pytest

from scpy_agent import cli, connection
from scpy_agent.config import ConnectionConfig, desktop_config, project_config


def export_config(path, **entries):
    config = {"name": "spectrochempy_assistant", "type": "stdio", "command": sys.executable, "args": []}
    path.write_text(json.dumps(config | entries), encoding="utf-8")


def test_desktop_export_preserves_argument_boundaries(tmp_path):
    config_path = tmp_path / "MCP config.json"
    launch = ["-c", "print('é')", "/path with spaces", "--desktop-command", '["/path with spaces"]']
    export_config(config_path, args=launch, env={"PYINSTALLER_RESET_ENVIRONMENT": "1"})
    config = desktop_config(config_path)
    assert config.command == Path(sys.executable)
    assert config.args == tuple(launch)
    assert config.reset_pyinstaller


@pytest.mark.parametrize("entries", [
    {"type": "http"}, {"command": "python"}, {"command": "/missing/executable"},
    {"args": ["--argument", 123]}, {"env": {"OPENAI_API_KEY": "secret"}},
])
def test_rejects_malformed_or_unsupported_exports(tmp_path, entries):
    config_path = tmp_path / "config.json"
    export_config(config_path, **entries)
    with pytest.raises(ValueError):
        desktop_config(config_path)


def test_project_does_not_find_a_launcher_in_the_current_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", ".")
    fake_launcher = tmp_path / "spectrochempy-assistant-project"
    fake_launcher.touch(mode=0o700)
    with pytest.raises(ValueError, match="--project-launcher"):
        project_config(tmp_path, None, saved_only=False)
    config = project_config(tmp_path, Path(sys.executable), saved_only=True)
    assert config.args == ("mcp", "serve", str(tmp_path), "--saved-only")


def test_cli_requires_explicit_launch_when_unattended(tmp_path, monkeypatch, capsys):
    config_path = tmp_path / "config.json"
    export_config(config_path)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    assert cli.main(["doctor", "--mcp-config", str(config_path)]) == 1
    output = capsys.readouterr()
    assert "pass --yes" in output.err
    assert not output.out


def test_cli_hides_malformed_server_output(tmp_path, caplog, capsys):
    pytest.importorskip("pydantic_ai.mcp")
    config_path = tmp_path / "config.json"
    export_config(config_path, args=["-c", "print('SYNTHETIC_' + 'PRIVATE_RELAY_VALUE', flush=True)"])
    assert cli.main(["doctor", "--mcp-config", str(config_path), "--yes"]) == 1
    output = capsys.readouterr()
    assert "Could not start the MCP server" in output.err
    assert "SYNTHETIC_PRIVATE_RELAY_VALUE" not in output.out + output.err + caplog.text


@pytest.fixture
def peer(tmp_path, monkeypatch):
    pytest.importorskip("pydantic_ai.mcp")
    script = Path(__file__).with_name("mcp_peer.py").resolve()
    trace = tmp_path / "private trace é.jsonl"
    for key in ("OPENAI_API_KEY", "MISTRAL_API_KEY", "PYTHONPATH", "SENTINEL_SECRET"):
        monkeypatch.setenv(key, "must-not-be-inherited")
    monkeypatch.setenv("DISPLAY", ":5")
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-7")

    def start(mode, behavior="ok"):
        return ConnectionConfig(mode, Path(sys.executable), (str(script), mode, behavior, str(trace)), mode == "desktop")

    return start, trace


@pytest.mark.parametrize("mode", ["desktop", "project-live", "project-saved"])
def test_offline_doctor_uses_a_single_scoped_server(peer, mode, capfd):
    start, trace = peer
    output = "\n".join(asyncio.run(connection.doctor(start(mode), "synthetic-id")))
    assert f"MCP connected ({mode})" in output
    assert "get_study_context" in output
    assert ("read_open_notebook" in output) == (mode != "project-saved")
    assert ("Live notebook sharing: unshared" in output) == (mode == "project-live")
    assert "private" not in output
    assert "private server stderr" not in capfd.readouterr().err
    process, *calls = map(json.loads, trace.read_text(encoding="utf-8").splitlines())
    assert process["inherited"] == []
    assert process["reset"] == ("1" if mode == "desktop" else None)
    if mode == "desktop":
        assert [item["action"] for item in calls] == ["get_active_context", "list_studies"]
        assert (process["display"], process["wayland"]) == (":5", "wayland-7")
    else:
        assert {"action": "open_study", "study": "synthetic-id", "selector": "id"} in calls
        assert calls[-1] == {"action": "get_agent_capabilities", "handle": "private-handle"}
        assert (process["display"], process["wayland"]) == (None, None)
    assert {item["action"] for item in calls} <= {
        "get_active_context", "list_studies", "open_study", "get_agent_capabilities",
    }
    if os.name == "posix":
        with pytest.raises(ProcessLookupError):
            os.kill(process["pid"], 0)


@pytest.mark.parametrize(("mode", "behavior", "message"), [
    ("desktop", "no-workspace", "Select an Assistant workspace"),
    ("project-saved", "disabled", "Check that its MCP grant is enabled"),
    ("project-live", "revoked", "check project capabilities"),
])
def test_offline_failure_reports_stage_without_server_details(peer, mode, behavior, message):
    start, _ = peer
    with pytest.raises(connection.DiagnosticError, match=message) as error:
        asyncio.run(connection.doctor(start(mode, behavior), "synthetic-id"))
    assert "Private path" not in str(error.value)


def test_study_timeout_closes_child(peer, monkeypatch):
    start, trace = peer
    monkeypatch.setattr(connection, "PROJECT_STUDY_TIMEOUT", 1)
    with pytest.raises(connection.DiagnosticError, match="open the project study"):
        asyncio.run(connection.doctor(start("project-live", "timeout"), "synthetic-id"))
    if os.name == "posix":
        child = json.loads(trace.read_text(encoding="utf-8").splitlines()[0])["pid"]
        with pytest.raises(ProcessLookupError):
            os.kill(child, 0)


def test_study_alias_is_rejected_before_opening(peer):
    start, trace = peer
    with pytest.raises(connection.DiagnosticError, match="exact ID"):
        asyncio.run(connection.doctor(start("desktop"), "alias"))
    calls = [json.loads(line)["action"] for line in trace.read_text(encoding="utf-8").splitlines()[1:]]
    assert calls == ["get_active_context", "list_studies"]
