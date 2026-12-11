import json
import os
from pathlib import Path

import pytest

from scpy_installer.external_agent import StudyContext, external_agents, start_agent
from scpy_installer.study_files import create_study_files


@pytest.fixture
def workspace(tmp_path):
    root = tmp_path.resolve()
    workspace = root / "workspace"
    workspace.mkdir()
    (root / ".spectrochempy-workspace.json").write_text(json.dumps({
        "kind": "spectrochempy-workspace-prototype-v1",
        "id": "a" * 32, "root": str(root), "status": "ready",
    }))
    create_study_files(workspace, "First study", [])
    create_study_files(workspace, "Second study", [])
    return root


def test_agent_stays_bound_to_original_study(workspace):
    root = workspace / "workspace"
    binding = StudyContext(root, "studies/first-study")
    other = StudyContext(root, "studies/second-study")
    assert binding.snapshot()["kernel_state"] == "not_inspected"
    assert binding.snapshot()["notebook"] == "studies/first-study/first-study.ipynb"
    assert other.snapshot()["study_id"] != binding.identity
    with pytest.raises(ValueError, match="study has changed"):
        StudyContext(root, "studies/second-study", binding.identity)
    record = binding.folder / "study.json"
    data = json.loads(record.read_text())
    record.write_text(json.dumps({**data, "id": "b" * 32}))
    with pytest.raises(ValueError, match="study has changed"):
        binding.snapshot()


@pytest.mark.parametrize("status", ["ready", "installing", "failed"])
def test_only_private_configured_executables_are_listed(workspace, monkeypatch, status):
    from scpy_installer import external_agent

    connectors = workspace / "connectors"
    connectors.mkdir()
    (connectors / "state.json").write_text(json.dumps({
        "kind": "spectrochempy-private-connectors-v1",
        "agents": ["codex", "claude", "opencode"], "status": status,
    }))
    monkeypatch.setattr(external_agent.sys, "platform", "linux")
    private = connectors / "bin" / "codex"
    monkeypatch.setattr(external_agent.shutil, "which", lambda name, path: (
        str(private) if name == "codex" else str(Path("/usr/bin") / name)
    ))
    assert external_agents(workspace) == ({"codex": str(private)} if status == "ready" else {})


@pytest.mark.skipif(os.name == "nt", reason="The macOS launcher uses POSIX executable permissions.")
def test_macos_launcher_opens_bound_command(workspace, monkeypatch):
    from importlib import util
    from scpy_installer import external_agent

    monkeypatch.setattr(external_agent.sys, "platform", "darwin")
    monkeypatch.setattr(util, "find_spec", lambda name: object())
    monkeypatch.setattr(external_agent, "external_agents", lambda root: {"codex": "codex"})
    binding = StudyContext(workspace / "workspace", "studies/first-study")
    seen = []

    def opened(command, **kwargs):
        assert command[:3] == ["open", "-a", "Terminal"]
        launcher = Path(command[3])
        assert launcher.stat().st_mode & 0o777 == 0o700
        assert kwargs["cwd"] == binding.folder
        seen.append(launcher.read_text())

    monkeypatch.setattr(external_agent.subprocess, "run", opened)
    start_agent(workspace, binding, "codex")
    assert f"--study-id {binding.identity}" in seen[0]
    assert "--study studies/first-study" in seen[0]


def test_codex_configuration_keeps_unicode_paths():
    import tomllib

    from scpy_installer.external_agent import agent_command

    server = ["/tmp/🔬/controller", "agent-mcp", "/tmp/étude 🔬", "path\\with\x7f"]
    command = agent_command("codex", "codex", server, {"PYTHONPATH": "/tmp/🔬"})
    config = tomllib.loads("\n".join(command[2::2]))["mcp_servers"]["spectrochempy_study"]
    assert config["command"] == server[0]
    assert config["args"] == server[1:]
    assert config["env"]["PYTHONPATH"] == "/tmp/🔬"


def test_external_instructions_stay_with_saved_study(workspace):
    context = StudyContext(workspace / "workspace", "studies/first-study").snapshot()
    assert "Saved context does not establish which objects are loaded" in context["instructions"]
    assert "Use the existing Jupyter notebook tools" not in context["instructions"]


def test_windows_requires_exe_instead_of_npm_batch_shim(workspace, monkeypatch):
    from scpy_installer import external_agent

    connectors = workspace / "connectors"
    connectors.mkdir()
    (connectors / "state.json").write_text(json.dumps({
        "kind": "spectrochempy-private-connectors-v1",
        "agents": ["codex", "claude"], "status": "ready",
    }))
    available = {
        "codex": str(connectors / "npm" / "node_modules" / ".bin" / "codex.cmd"),
        "claude.exe": str(connectors / "bin" / "claude.exe"),
    }
    monkeypatch.setattr(external_agent.sys, "platform", "win32")
    monkeypatch.setattr(external_agent.shutil, "which", lambda name, path: available.get(name))
    assert external_agents(workspace) == {"claude": available["claude.exe"]}
