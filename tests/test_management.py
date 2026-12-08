"""Protect shared packages and validate individual maintenance operations."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from scpy_installer import management
from scpy_installer import startup
from scpy_installer.connectors import install_connectors


def test_plugin_update_constrains_other_packages_only(tmp_path):
    (tmp_path / "checks").mkdir()
    commands = []
    runner = SimpleNamespace(run_command=lambda command, env: commands.append([str(part) for part in command]))
    management._manage_plugin(tmp_path, {"id": "my-plugin", "source": "PyPI"}, "update", None, Path("uv"), runner, {}, {"packages": [
        {"name": "my-plugin", "version": "1.0"}, {"name": "spectrochempy", "version": "1.4.0"}, {"name": "numpy", "version": "2.4.0"},
    ]})
    assert (tmp_path / "checks" / "requirements-before-update.txt").read_text() == "spectrochempy==1.4.0\nnumpy==2.4.0\n"
    assert "--dry-run" in commands[0]
    assert "--upgrade-package" in commands[1]
    assert commands[1][-1] == "my-plugin"
    assert commands[2][3:5] == ["check", "--python"]


def test_required_plugin_cannot_be_removed(tmp_path):
    runner = SimpleNamespace(run_command=lambda *args: pytest.fail("Must not uninstall"))
    with pytest.raises(ValueError, match="required by: another-plugin"):
        management._manage_plugin(tmp_path, {"id": "my-plugin", "dependents": ["another-plugin"]}, "uninstall", None, Path("uv"), runner, {}, {})


def test_protected_core_package_cannot_be_managed_as_plugin(tmp_path):
    with pytest.raises(ValueError, match="Core workspace"):
        management._manage_plugin(tmp_path, {"id": "spectrochempy"}, "uninstall", None, None, None, {}, {})


def test_wheel_update_requires_explicit_replacement(tmp_path):
    with pytest.raises(ValueError, match="replacement"):
        management._manage_plugin(tmp_path, {"id": "my-plugin", "source": "wheel"}, "update", None, None, None, {}, {})


def test_replacement_project_must_match_selected_distribution(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\nname="other-plugin"\n[project.entry-points."spectrochempy.plugins"]\nx="x:Plugin"\n')
    with pytest.raises(ValueError, match="same distribution"):
        management._manage_plugin(tmp_path, {"id": "my-plugin", "source": "project"}, "update", str(tmp_path), None, None, {}, {})


def test_adding_connector_does_not_downgrade_existing_updated_agent(tmp_path, monkeypatch):
    directory = tmp_path / "connectors"
    directory.mkdir()
    (directory / "state.json").write_text(json.dumps({"kind": management.STATE_KIND, "agents": ["codex"], "status": "ready"}))
    commands = []
    monkeypatch.setattr("scpy_installer.connectors.install_node", lambda *args: directory / "node")
    monkeypatch.setattr("scpy_installer.connectors.shutil.which", lambda *args, **kwargs: "private-agent")
    monkeypatch.setattr("scpy_installer.connectors._connection_guide", lambda *args: None)
    monkeypatch.setattr("scpy_installer.connectors.install_windows_commands", lambda *args: None)
    install_connectors(tmp_path, ["claude"], Path("uv"), lambda command, env: commands.append([str(part) for part in command]), {}, lambda text: None)
    assert len(commands) == 1
    assert any("claude-agent-acp" in part for part in commands[0])
    assert not any(part.startswith(("@openai/codex", "@agentclientprotocol/codex-acp")) for part in commands[0])


def test_opencode_update_keeps_supported_major(tmp_path, monkeypatch):
    directory = tmp_path / "connectors"
    directory.mkdir()
    state = {"kind": management.STATE_KIND, "agents": ["codex", "opencode"], "status": "ready"}
    (directory / "state.json").write_text(json.dumps(state))
    commands = []
    runner = SimpleNamespace(run_command=lambda command, env: commands.append([str(part) for part in command]))
    monkeypatch.setattr(management, "_connection_guide", lambda *args: None)
    monkeypatch.setattr(management, "install_windows_commands", lambda *args: None)
    management._manage_connector(tmp_path, "opencode", "update", Path("uv"), runner, {})
    assert "opencode-ai@^1" in commands[0]
    assert not any(part.startswith(("@openai/codex", "@agentclientprotocol/codex-acp")) for part in commands[0])


def test_startup_reports_early_exit(tmp_path):
    with pytest.raises(RuntimeError, match="stopped during startup"):
        startup.wait_for_jupyter(tmp_path, SimpleNamespace(poll=lambda: 1), 0)


def test_startup_timeout_keeps_process_running(tmp_path):
    with pytest.raises(TimeoutError, match="left running"):
        startup.wait_for_jupyter(tmp_path, SimpleNamespace(poll=lambda: None), 0, timeout=0)


def test_startup_ignores_stale_or_unrelated_server_and_waits_for_status(tmp_path, monkeypatch):
    runtime = tmp_path / "config" / "runtime"
    runtime.mkdir(parents=True)
    (runtime / "jpserver-123.json").write_text(json.dumps({"root_dir": str(tmp_path / "workspace"), "hostname": "127.0.0.1", "port": 8889, "token": "test-only-token"}))
    requests = []

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    def open_status(request, **kwargs):
        requests.append(request)
        return Response()

    monkeypatch.setattr(startup.urllib.request, "urlopen", open_status)
    assert startup.wait_for_jupyter(tmp_path, SimpleNamespace(poll=lambda: None), 0) == "http://127.0.0.1:8889/lab"
    assert requests[0].full_url.endswith("/api/status")


def test_password_startup_uses_public_version_probe_without_disclosing_password(tmp_path,monkeypatch):
    runtime=tmp_path/'config/runtime';runtime.mkdir(parents=True)
    (runtime/'jpserver-1.json').write_text(json.dumps({'root_dir':str(tmp_path/'workspace'),'hostname':'127.0.0.1','port':8890,'token':'','password':True}))
    from io import BytesIO
    class Response(BytesIO):
        status=200
    urls=[]
    def public_version(request,**kwargs):
        urls.append(request.full_url)
        return Response(b'{"version":"2.21.1"}')
    monkeypatch.setattr(startup.urllib.request,'urlopen',public_version)
    assert startup.wait_for_jupyter(tmp_path,SimpleNamespace(poll=lambda:None),0)=='http://127.0.0.1:8890/lab'
    assert urls==['http://127.0.0.1:8890/api']
