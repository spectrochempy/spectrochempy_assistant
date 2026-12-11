"""Connector selection, private command discovery and existing workspace preservation."""

import json
import os
import uuid

import pytest

from scpy_installer import core
from scpy_installer.connectors import node_archive
from scpy_installer.connectors import selected_agents
from scpy_installer.launcher import workspace_environment


@pytest.mark.parametrize("system,machine,expected", [
    ("Linux", "x86_64", "node-v24.23.0-linux-x64.tar.xz"),
    ("Darwin", "arm64", "node-v24.23.0-darwin-arm64.tar.xz"),
    ("Windows", "AMD64", "node-v24.23.0-win-x64.zip"),
])
def test_official_node_archive_mapping(system, machine, expected):
    assert node_archive("24.23.0", system, machine) == expected


def test_unsupported_node_platform_fails_before_download():
    with pytest.raises(ValueError, match="Unsupported"):
        node_archive("24.23.0", "OtherOS", "x86_64")


def test_unknown_agent_is_rejected():
    with pytest.raises(ValueError, match="Unknown connectors"):
        selected_agents(["codex", "made-up-agent"])
    assert selected_agents(["codex", "codex", "claude"]) == ["codex", "claude"]


def test_private_agent_commands_take_priority_over_host_installations(tmp_path):
    private = tmp_path / "connectors" / "bin"
    private.mkdir(parents=True)
    env = workspace_environment(tmp_path, base={"PATH": "/host-agents"})
    assert env["PATH"].split(os.pathsep)[0] == str(private)
    assert env["PATH"].split(os.pathsep)[-1] == "/host-agents"


def installation(root):
    root.mkdir()
    (root / "logs").mkdir()
    (root / "workspace").mkdir()
    (root / "workspace" / "measurement.spa").write_bytes(b"unique measurement")
    (root / "start.py").write_text("# user's previous launcher\n")
    (root / core.MARKER).write_text(json.dumps({
        "kind": core.KIND, "id": uuid.uuid4().hex, "root": str(root),
        "status": "ready", "ai": True,
    }))
    return root


def test_adding_connectors_preserves_existing_data_and_backs_up_launcher(tmp_path, monkeypatch):
    root = installation(tmp_path / "existing")

    def fake_install(folder, names, *args):
        (folder / "connectors").mkdir()
        return names

    monkeypatch.setattr(core, "install_connectors", fake_install)
    core.configure_existing(root, ["codex", "claude"], uv=tmp_path / "unused-uv", emit=lambda text: None)
    assert (root / "workspace" / "measurement.spa").read_bytes() == b"unique measurement"
    assert (root / "connectors" / "start.py.before-connectors").read_text() == "# user's previous launcher\n"
    assert "agent_paths" in (root / "start.py").read_text()
    assert json.loads((root / core.MARKER).read_text())["connectors"] == ["codex", "claude"]
    assert not (root / ".connectors-install.lock").exists()


def test_connector_installation_lock_preserves_existing_workspace(tmp_path):
    root = installation(tmp_path / "existing")
    (root / ".connectors-install.lock").mkdir()
    with pytest.raises(ValueError, match="already running"):
        core.configure_existing(root, ["codex"], uv=tmp_path / "unused-uv")
    assert (root / "workspace" / "measurement.spa").read_bytes() == b"unique measurement"


def test_native_ai_interface_can_be_installed_without_external_agents(tmp_path, monkeypatch):
    root = installation(tmp_path / "native-ai")
    marker = root / core.MARKER
    value = json.loads(marker.read_text())
    value["ai"] = False
    marker.write_text(json.dumps(value))
    calls = []
    monkeypatch.setattr(core.CommandRunner, "run_command", lambda self, command, env: calls.append(command))
    monkeypatch.setattr(core, "install_connectors", lambda *a, **k: pytest.fail("no external agent installation"))
    core.configure_existing(root, [], interface_only=True, uv=tmp_path / "uv", emit=lambda line: None)
    assert any("jupyter-ai[jupyternaut,rtc]==3.2.0" in call for call in calls)
    runtime = next(call for call in calls if "install" in call)
    assert runtime[runtime.index("--only-binary") + 1] == ":all:"
    assert json.loads(marker.read_text())["ai"] is True
    assert not (root / "connectors").exists()
    assert (root / "workspace/measurement.spa").read_bytes() == b"unique measurement"
