"""Restore software at its original path, preserving user content and compensating failure."""

import json
import shutil
from types import SimpleNamespace

import pytest

from scpy_installer import core
from scpy_installer import management
from scpy_installer import recovery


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
    (workspace / "connectors").symlink_to(tmp_path, target_is_directory=True)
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


def test_failed_update_keeps_a_usable_restore_point(workspace, monkeypatch):
    inventory = {"plugins": [{"id": "demo", "version": "1.0"}], "packages": [], "connectors": []}
    monkeypatch.setattr(management, "inspect_extensions", lambda *args, **kwargs: inventory)

    def fail(*args):
        (workspace / "env/version").write_text("partially updated")
        raise RuntimeError("update failed")

    monkeypatch.setattr(management, "_manage_plugin", fail)
    with pytest.raises(RuntimeError, match="update failed"):
        management.manage_extension(workspace, "plugins", "demo", "update", uv="/not-executed")
    identifier = recovery.list_snapshots(workspace)[0]["id"]
    recovery.restore_snapshot(workspace, identifier, verify=lambda root: None)
    assert (workspace / "env/version").read_text() == "old"
