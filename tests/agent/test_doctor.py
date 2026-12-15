import asyncio
import json
import logging
import os
import subprocess
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

from scpy_agent import cli, config, connection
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


def test_project_finds_the_windows_executable_on_absolute_path(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "WINDOWS", True)
    wrapper_dir = tmp_path / "wrapper"
    wrapper_dir.mkdir()
    (wrapper_dir / "spectrochempy-assistant-project.exe.cmd").touch(mode=0o700)
    monkeypatch.setenv("PATH", os.pathsep.join(map(str, (wrapper_dir, tmp_path))))
    launcher = tmp_path / "spectrochempy-assistant-project.exe"
    launcher.touch(mode=0o700)
    assert project_config(tmp_path, None, saved_only=False).command == launcher


def test_cli_requires_explicit_launch_when_unattended(tmp_path, monkeypatch, capsys):
    config_path = tmp_path / "config.json"
    export_config(config_path)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    assert cli.main(["doctor", "--mcp-config", str(config_path)]) == 1
    output = capsys.readouterr()
    assert "pass --yes" in output.err
    assert not output.out


@pytest.mark.parametrize(("timeout_args", "expected_timeout"), [([], 90), (["--mcp-startup-timeout", "120"], 120)])
def test_cli_preserves_opaque_study_ids(tmp_path, monkeypatch, timeout_args, expected_timeout):
    config_path = tmp_path / "config.json"
    export_config(config_path)
    opaque_id = " synthetic-id "

    async def check_id(config, study_id):
        assert study_id == opaque_id
        assert config.startup_timeout == expected_timeout
        return []

    monkeypatch.setattr(cli, "doctor", check_id)
    assert cli.main(["doctor", "--mcp-config", str(config_path), "--study-id", opaque_id, "--yes", *timeout_args]) == 0


@pytest.mark.parametrize("timeout", ["0", "301"])
def test_cli_rejects_out_of_range_startup_timeouts(timeout, capsys):
    with pytest.raises(SystemExit) as failure:
        cli.main(["doctor", "--project", ".", "--mcp-startup-timeout", timeout])
    assert failure.value.code == 2
    assert "--mcp-startup-timeout must be from 1 to 300 seconds" in capsys.readouterr().err


def test_cli_sanitizes_launcher_filesystem_errors(tmp_path, monkeypatch, capsys):
    config_path = tmp_path / "config.json"
    export_config(config_path)
    is_file = Path.is_file

    def fail_launcher_path(path):
        if path == Path(sys.executable):
            raise OSError("private launcher path failure")
        return is_file(path)

    monkeypatch.setattr(Path, "is_file", fail_launcher_path)
    assert cli.main(["doctor", "--mcp-config", str(config_path), "--yes"]) == 1
    error = capsys.readouterr().err
    assert "launcher is missing or not executable" in error
    assert "private launcher path failure" not in error


@pytest.mark.parametrize(("source", "message"), [
    ("--mcp-config", "valid small JSON export"),
    ("--project", "existing Assistant project directory"),
])
def test_cli_sanitizes_unresolvable_home_paths(source, message, monkeypatch, capsys):
    def fail_home_path(_path):
        raise RuntimeError("private home path failure")

    monkeypatch.setattr(Path, "expanduser", fail_home_path)
    assert cli.main(["doctor", source, "~unresolvable/project", "--yes"]) == 1
    error = capsys.readouterr().err
    assert message in error
    assert "private home path failure" not in error


@pytest.mark.parametrize("frame", [
    "SYNTHETIC_PRIVATE_RELAY_VALUE",
    ('{"jsonrpc":"2.0","method":"notifications/message",'
     '"params":{"level":"invalid-level","data":"SYNTHETIC_PRIVATE_RELAY_VALUE"}}'),
])
def test_cli_hides_malformed_server_output(tmp_path, caplog, capsys, frame):
    pytest.importorskip("pydantic_ai.mcp")
    config_path = tmp_path / "config.json"
    code = ("import sys, time; sys.stdin.readline(); "
            f"print(bytes.fromhex({frame.encode().hex()!r}).decode(), flush=True); time.sleep(0.5)")
    export_config(config_path, args=["-c", code])
    log_threshold = logging.getLogger().manager.disable
    assert cli.main(["doctor", "--mcp-config", str(config_path), "--yes"]) == 1
    output = capsys.readouterr()
    assert "Could not start the MCP server" in output.err
    assert "SYNTHETIC_PRIVATE_RELAY_VALUE" not in output.out + output.err + caplog.text
    assert logging.getLogger().manager.disable == log_threshold


def test_cli_hides_invalid_sdk_environment_settings(tmp_path):
    pytest.importorskip("pydantic_ai.mcp")
    config_path = tmp_path / "config.json"
    export_config(config_path)
    private = "SYNTHETIC_PRIVATE_SETTINGS_VALUE"
    env = dict(os.environ, FASTMCP_CLIENT_INIT_TIMEOUT=private,
               PYTHONPATH=str(Path(__file__).resolve().parents[2] / "src"))
    result = subprocess.run(
        [sys.executable, "-m", "scpy_agent.cli", "doctor", "--mcp-config", str(config_path), "--yes"],
        check=False, env=env, capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 1
    assert "Could not initialize the MCP client" in result.stderr
    assert private not in result.stdout + result.stderr


@pytest.fixture
def peer(tmp_path, monkeypatch):
    pytest.importorskip("pydantic_ai.mcp")
    monkeypatch.setattr(connection, "WINDOWS", False)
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
        expected = {"study_id": "synthetic-id"} if mode == "project-live" else {"handle": None}
        assert calls == [{"action": "list_studies"}, {"action": "get_agent_capabilities", **expected}]
        assert (process["display"], process["wayland"]) == (None, None)
    if os.name == "posix":
        with pytest.raises(ProcessLookupError):
            os.kill(process["pid"], 0)


@pytest.mark.parametrize(("mode", "behavior", "message"), [
    ("desktop", "no-workspace", "Select an Assistant workspace"),
    ("desktop", "malformed-list", "Could not verify the study ID"),
    ("desktop", "invalid-entry", "Could not verify the study ID"),
    ("project-saved", "disabled", "Check that its MCP grant is enabled"),
    ("project-live", "revoked", "check project capabilities"),
    ("project-live", "wrong-live", "check project capabilities"),
    ("project-live", "missing-document", "did not report sharing"),
])
def test_offline_failure_reports_stage_without_server_details(peer, mode, behavior, message):
    start, _ = peer
    with pytest.raises(connection.DiagnosticError, match=message) as error:
        asyncio.run(connection.doctor(start(mode, behavior), "synthetic-id"))
    assert "Private path" not in str(error.value)


def test_capability_timeout_closes_child(peer, monkeypatch):
    start, trace = peer
    monkeypatch.setattr(connection, "CALL_TIMEOUT", 2)
    with pytest.raises(connection.DiagnosticError, match="check project capabilities"):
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


def test_desktop_rejects_a_duplicate_study_id(peer):
    start, trace = peer
    with pytest.raises(connection.DiagnosticError, match="ambiguous"):
        asyncio.run(connection.doctor(start("desktop", "duplicate"), "synthetic-id"))
    calls = [json.loads(line)["action"] for line in trace.read_text(encoding="utf-8").splitlines()[1:]]
    assert calls == ["get_active_context", "list_studies"]


def test_desktop_ignores_legacy_studies_without_an_id(peer):
    start, _ = peer
    lines = asyncio.run(connection.doctor(start("desktop", "legacy-entry"), "synthetic-id"))
    assert "Study checked by ID: 'synthetic-id'" in lines


def test_live_project_without_study_checks_general_capabilities(peer):
    start, trace = peer
    output = "\n".join(asyncio.run(connection.doctor(start("project-live"), None)))
    assert "MCP connected (project-live)" in output
    assert "Live notebook sharing" not in output
    calls = [json.loads(line) for line in trace.read_text(encoding="utf-8").splitlines()[1:]]
    assert calls == [{"action": "get_agent_capabilities", "handle": None}]


def test_windows_desktop_checks_running_application_without_launching(peer, monkeypatch):
    start, trace = peer
    monkeypatch.setattr(connection, "WINDOWS", True)
    assert "MCP connected (desktop)" in asyncio.run(connection.doctor(start("desktop"), None))
    calls = [json.loads(line)["action"] for line in trace.read_text(encoding="utf-8").splitlines()[1:]]
    assert calls == ["connect", "get_active_context"]
    with pytest.raises(connection.DiagnosticError, match="Open Assistant"):
        asyncio.run(connection.doctor(start("desktop", "not-running"), None))
    calls = [json.loads(line)["action"] for line in trace.read_text(encoding="utf-8").splitlines()[1:]]
    assert calls == ["connect"]


@pytest.mark.parametrize(("properties", "duplicate", "message"), [
    ({}, False, "Update Assistant Desktop"),
    ({"start_desktop": None}, False, "Update Assistant Desktop"),
    ({"start_desktop": {"type": "string"}}, False, "Update Assistant Desktop"),
    ({"start_desktop": {"type": "boolean"}}, True, "duplicate tool names"),
])
def test_windows_desktop_rejects_incompatible_tool_schemas(peer, monkeypatch, properties, duplicate, message):
    start, _ = peer
    monkeypatch.setattr(connection, "WINDOWS", True)

    class LegacyTools:
        async def list_tools(self):
            advertised = [SimpleNamespace(name=name, inputSchema={"properties": properties}) for name in (
                "connect_assistant", "list_studies", "open_study", "get_study_context", "get_active_context",
            )]
            if duplicate:
                advertised.append(advertised[0])
            return advertised

        async def direct_call_tool(self, name, args):
            pytest.fail(f"The diagnostic must not call {name} with a legacy launcher on Windows")

    @asynccontextmanager
    async def connect_legacy(_config):
        yield LegacyTools()

    monkeypatch.setattr(connection, "connect", connect_legacy)
    with pytest.raises(connection.DiagnosticError, match=message):
        asyncio.run(connection.doctor(start("desktop"), None))


def test_windows_refuses_sdk_substitution_of_the_consented_executable(peer, monkeypatch):
    from mcp.os.win32 import utilities

    start, trace = peer
    monkeypatch.setattr(connection, "WINDOWS", True)
    monkeypatch.setattr(utilities, "get_windows_executable_command", lambda path: path + ".cmd")
    with pytest.raises(connection.DiagnosticError, match="resolves to a different file"):
        asyncio.run(connection.doctor(start("desktop"), None))
    assert not trace.exists()
