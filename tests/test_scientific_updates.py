"""Scientific channel resolution and transactional updates preserve the workspace."""

import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from scpy_installer import core, scientific_updates as updates


@pytest.fixture
def workspace(tmp_path):
    root = tmp_path / "installation"
    for name in ("env", "checks", "logs", "workspace"):
        (root / name).mkdir(parents=True)
    marker = {"kind": core.KIND, "id": "a" * 32, "root": str(root), "status": "ready"}
    (root / core.MARKER).write_text(json.dumps(marker))
    (root / "workspace" / "analysis.ipynb").write_text("unique notebook")
    return root


def inventory(core_version="1.0.0", plugin="0.1.0", source="PyPI"):
    return {
        "packages": [
            {"name": "spectrochempy", "version": core_version},
            {"name": "spectrochempy-nmr", "version": plugin},
            {"name": "jupyterlab", "version": "4.6.7"},
        ],
        "plugins": [
            {"id": "spectrochempy-nmr", "name": "nmr", "version": plugin, "source": source}
        ],
        "connectors": [],
    }


def test_release_resolution_excludes_yanked_development_and_non_rc_prereleases(monkeypatch):
    versions = {
        value: [{"yanked": False}]
        for value in ("1.0", "1.1rc1", "1.1rc2", "1.2b1", "1.3.dev2", "legacy_bad")
    }
    versions["2.0"] = [{"yanked": True}]
    monkeypatch.setattr(updates, "_json", lambda url: {"releases": versions})
    assert updates.published_version("spectrochempy", "stable") == "1.0"
    assert updates.published_version("spectrochempy", "rc") == "1.1rc2"
    monkeypatch.setattr(updates, "_json", lambda url: {"releases": {"1.0": [{"yanked": False}]}})
    with pytest.raises(ValueError, match="No RC"):
        updates.published_version("spectrochempy", "rc")


def test_startup_checks_commit_even_when_version_number_did_not_change(workspace, monkeypatch):
    data = json.loads((workspace / core.MARKER).read_text())
    data["scientific_channels"] = {
        "spectrochempy-nmr": {"channel": "latest", "revision": "a" * 40, "version": "0.1.0"}
    }
    (workspace / core.MARKER).write_text(json.dumps(data))
    monkeypatch.setattr(updates, "master_revision", lambda repo: "b" * 40)
    monkeypatch.setattr(updates, "published_version", lambda *args: "1.0.0")
    checked = updates.check_updates(workspace, inventory=inventory())
    assert updates.startup_selection(checked) == {"spectrochempy-nmr": {"channel": "latest"}}
    checked["auto_update_latest"] = False
    assert updates.startup_selection(checked) == {}
    summary = updates.workspace_summary(inventory(), "closed", checked)
    assert "nmr 0.1.0 [latest] @ aaaaaaaaaa" in summary
    assert "bbbbbbbbbb" in summary and "SpectroChemPy 1.0.0" in summary


def test_offline_check_is_not_reported_as_up_to_date(workspace, monkeypatch):
    monkeypatch.setattr(
        updates, "published_version", lambda *args: (_ for _ in ()).throw(OSError("offline"))
    )
    checked = updates.check_updates(workspace, inventory=inventory())
    assert all(row.get("error") for row in checked["components"])
    assert updates.startup_selection(checked) == {}
    assert "update check unavailable" in updates.workspace_summary(inventory(), "closed", checked)


def test_notification_checks_distinguish_newer_versions_from_source_switches(workspace, monkeypatch):
    before = (workspace / core.MARKER).read_bytes()
    monkeypatch.setattr(updates, "published_version", lambda *args: "1.0.0")
    checked = updates.check_updates(workspace, inventory=inventory(core_version="1.5.0.dev1", plugin="0.1.0"))
    rows = {row["package"]: row for row in checked["components"]}
    assert rows["spectrochempy"]["needs_update"]  # Explicit Software can still change channel.
    assert not rows["spectrochempy"]["newer_available"]  # A notification must not propose a downgrade.
    assert rows["spectrochempy-nmr"]["newer_available"]
    assert (workspace / core.MARKER).read_bytes() == before


@pytest.mark.parametrize("source", ["wheel", "direct", "project", "GitHub"])
def test_newer_pypi_release_does_not_notify_as_update_of_local_plugin(workspace, monkeypatch, source):
    monkeypatch.setattr(updates, "published_version", lambda *args: "1.5.0")
    checked = updates.check_updates(workspace, inventory=inventory(plugin="0.1.0", source=source))
    row = next(item for item in checked["components"] if item["package"] == "spectrochempy-nmr")
    assert row["needs_update"]  # Explicit source replacement remains possible in Software.
    assert row["source_change"]
    assert not row["newer_available"]


def test_switching_from_wheel_to_stable_replaces_same_version(workspace, monkeypatch):
    monkeypatch.setattr(updates, "published_version", lambda *args: "0.1.0")
    checked = updates.check_updates(
        workspace, {"spectrochempy-nmr": {"channel": "stable"}}, inventory=inventory(source="wheel")
    )
    assert checked["components"][0]["needs_update"]


def configure_transaction(workspace, monkeypatch, *, fail=False):
    calls = []
    original = (workspace / core.MARKER).read_bytes()
    monkeypatch.setattr("scpy_installer.restart.running_servers", lambda root: [])
    monkeypatch.setattr(
        updates,
        "inspect_extensions",
        lambda root, **kwargs: (
            inventory(plugin="0.2.0")
            if any("--dry-run" not in call and "install" in call for call in calls)
            else inventory()
        ),
    )
    monkeypatch.setattr(updates, "published_version", lambda *args: "0.2.0")
    monkeypatch.setattr("scpy_installer.restart.wait_for_workspace_python", lambda root: None)
    snapshots, restores = [], []
    monkeypatch.setattr(
        "scpy_installer.recovery.create_snapshot",
        lambda *args, **kwargs: snapshots.append("snapshot-id") or "snapshot-id",
    )

    def restore(root, identifier, **kwargs):
        from scpy_installer.recovery import RecoveryRequired, finish_recovery

        assert (root / ".connectors-install.lock").is_dir()
        with pytest.raises(RecoveryRequired):
            updates.update_scientific(root, {"spectrochempy-nmr": {"channel": "stable"}}, uv="/unused")
        assert identifier == "snapshot-id"
        restores.append(identifier)
        (root / core.MARKER).write_bytes(original)
        finish_recovery(kwargs["lock"])

    monkeypatch.setattr("scpy_installer.recovery.restore_snapshot", restore)

    def run(command, env, capture=False):
        values = [str(part) for part in command]
        calls.append(values)
        if fail and "check" in values:
            raise RuntimeError("incompatible plugin")
        return "spectrochempy==1.0.0\n" if "freeze" in values else ""

    monkeypatch.setattr(
        updates, "CommandRunner", lambda *args, **kwargs: SimpleNamespace(run_command=run)
    )
    return calls, snapshots, restores


def notification_expectation(workspace, selections):
    checked = updates.check_updates(workspace, selections, inventory=inventory())
    return {"workspace_revision": checked["workspace_revision"], "components": {
        row["package"]: {key: row.get(key) for key in ("installed", "channel", "available", "revision")}
        for row in checked["components"]
    }}


def test_first_scientific_update_migrates_launcher_without_opening_study(workspace, monkeypatch):
    from scpy_installer import recovery

    marker = workspace / core.MARKER
    marker.write_text(json.dumps({**json.loads(marker.read_text()), "profile": {}}))
    current = recovery._bundled_launcher_bytes()
    backup = "start.py.before-recovery-lock"
    if "SCPY_ALPHA1_LAUNCHER" in os.environ:
        legacy = Path(os.environ["SCPY_ALPHA1_LAUNCHER"]).read_bytes()
    else:
        # Keep local tests runnable from a source archive without Git history.
        legacy = b"# historical launcher\n"
        monkeypatch.setitem(core.LEGACY_LAUNCHERS, hashlib.sha256(legacy).hexdigest(), backup)
    if os.name == "nt":
        legacy = legacy.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    start = workspace / "start.py"
    start.write_bytes(legacy)
    snapshot = recovery.create_snapshot
    calls, _, restores = configure_transaction(workspace, monkeypatch)
    monkeypatch.setattr(recovery, "create_snapshot", snapshot)
    selections = {"spectrochempy-nmr": {"channel": "stable"}}
    expected = notification_expectation(workspace, selections)
    updates.update_scientific(workspace, selections, expected=expected, uv="uv", emit=lambda text: None)
    assert not restores
    assert [("--dry-run" in cmd) for cmd in calls if "install" in cmd] == [True, False]
    assert (workspace / backup).read_bytes() == legacy
    saved, = (workspace / "backups").glob("*/software/start.py")
    assert start.read_bytes() == saved.read_bytes() == current
    assert (workspace / "workspace/analysis.ipynb").read_text() == "unique notebook"
    assert not (workspace / recovery.LOCK).exists()


def test_notification_guard_allows_unchanged_requested_update(workspace, monkeypatch):
    calls, snapshots, restores = configure_transaction(workspace, monkeypatch)
    selections = {"spectrochempy-nmr": {"channel": "stable"}}
    expected = notification_expectation(workspace, selections)
    updates.update_scientific(workspace, selections, expected=expected, uv="uv", emit=lambda text: None)
    assert snapshots == ["snapshot-id"] and not restores
    assert any("install" in call and "--dry-run" not in call for call in calls)


@pytest.mark.parametrize("channel", ["pinned", "rc"])
def test_notification_rejects_configuration_changed_during_save_dialog(workspace, monkeypatch, channel):
    from scpy_installer import desktop_settings

    calls, snapshots, restores = configure_transaction(workspace, monkeypatch)
    selections = {"spectrochempy-nmr": {"channel": "stable"}}
    expected = notification_expectation(workspace, selections)
    monkeypatch.setattr(desktop_settings, "_session_servers", lambda root: [])
    changed = []

    def coordinated_save(root, operation, servers, **kwargs):
        marker = json.loads((root / core.MARKER).read_text())
        marker["scientific_channels"] = {"spectrochempy-nmr": {"channel": channel, "version": "0.1.0"}}
        (root / core.MARKER).write_text(json.dumps(marker))
        changed.append((root / core.MARKER).read_bytes())
        operation()

    monkeypatch.setattr(desktop_settings, "apply_change", coordinated_save)
    with pytest.raises(ValueError, match="configuration changed"):
        desktop_settings.execute(workspace, "scientific", {"selections": selections, "expected": expected})
    assert (workspace / core.MARKER).read_bytes() == changed[0]
    assert not calls and not snapshots and not restores
    assert not (workspace / ".connectors-install.lock").exists()


@pytest.mark.parametrize("change", ["inventory", "source", "target"])
def test_notification_rechecks_inventory_source_and_target_under_lock(workspace, monkeypatch, change):
    calls, snapshots, restores = configure_transaction(workspace, monkeypatch)
    selections = {"spectrochempy-nmr": {"channel": "stable"}}
    expected = notification_expectation(workspace, selections)
    original = (workspace / core.MARKER).read_bytes()
    if change == "inventory":
        monkeypatch.setattr(updates, "inspect_extensions", lambda *a, **k: inventory(plugin="0.15.0"))
    elif change == "source":
        monkeypatch.setattr(updates, "inspect_extensions", lambda *a, **k: inventory(source="wheel"))
    else:
        monkeypatch.setattr(updates, "published_version", lambda *a: "0.3.0")
    with pytest.raises(ValueError, match="software or available versions changed"):
        updates.update_scientific(workspace, selections, expected=expected, uv="uv", emit=lambda text: None)
    assert (workspace / core.MARKER).read_bytes() == original
    assert not calls and not snapshots and not restores
    assert (workspace / "workspace/analysis.ipynb").read_text() == "unique notebook"


def test_plugin_only_update_keeps_core_and_other_components_constrained(workspace, monkeypatch):
    calls, snapshots, restores = configure_transaction(workspace, monkeypatch)
    updates.update_scientific(
        workspace, {"spectrochempy-nmr": {"channel": "rc"}}, uv="uv", emit=lambda text: None
    )
    constraints = (workspace / "checks/scientific-constraints.txt").read_text()
    assert "spectrochempy==1.0.0" in constraints and "jupyterlab==4.6.7" in constraints
    assert "spectrochempy-nmr==" not in constraints
    assert snapshots == ["snapshot-id"] and not restores
    installs = [call for call in calls if "install" in call]
    assert "--dry-run" in installs[0] and "--dry-run" not in installs[1]
    assert "--reinstall-package" in installs[1]
    assert (workspace / "workspace/analysis.ipynb").read_text() == "unique notebook"
    assert (
        json.loads((workspace / core.MARKER).read_text())["scientific_channels"][
            "spectrochempy-nmr"
        ]["channel"]
        == "rc"
    )


def test_failed_install_validation_restores_software_and_releases_lock(workspace, monkeypatch):
    calls, snapshots, restores = configure_transaction(workspace, monkeypatch, fail=True)
    with pytest.raises(RuntimeError, match="incompatible plugin"):
        updates.update_scientific(
            workspace, {"spectrochempy-nmr": {"channel": "rc"}}, uv="uv", emit=lambda text: None
        )
    assert snapshots and restores == ["snapshot-id"]
    assert not (workspace / ".connectors-install.lock").exists()
    assert (workspace / "workspace/analysis.ipynb").read_text() == "unique notebook"


def test_open_jupyter_and_external_venv_are_not_modified(workspace, tmp_path, monkeypatch):
    monkeypatch.setattr("scpy_installer.restart.running_servers", lambda root: [{"port": 8888}])
    with pytest.raises(ValueError, match="Close JupyterLab"):
        updates.update_scientific(workspace, {"spectrochempy": {"channel": "latest"}})
    (workspace / "env").rmdir()
    external = tmp_path / "external"
    external.mkdir()
    (workspace / "env").symlink_to(external, target_is_directory=True)
    with pytest.raises(ValueError, match="managed workspace"):
        updates.update_scientific(workspace, {"spectrochempy": {"channel": "latest"}})
    assert external.is_dir() and not (workspace / ".connectors-install.lock").exists()


def test_automatic_preference_can_be_saved_without_touching_packages(workspace):
    before = (workspace / "workspace/analysis.ipynb").read_bytes()
    updates.save_automatic_updates(workspace, False)
    assert json.loads((workspace / core.MARKER).read_text())["auto_update_latest"] is False
    assert (workspace / "workspace/analysis.ipynb").read_bytes() == before


def test_unchanged_selected_latest_core_is_not_re_resolved_from_index(workspace, monkeypatch):
    calls, snapshots, restores = configure_transaction(workspace, monkeypatch)
    marker = json.loads((workspace / core.MARKER).read_text())
    marker["scientific_channels"] = {
        "spectrochempy": {"channel": "latest", "revision": "a" * 40, "version": "1.0.0"}
    }
    (workspace / core.MARKER).write_text(json.dumps(marker))
    monkeypatch.setattr(
        updates, "master_revision", lambda repo: "a" * 40 if repo == updates.CORE_REPO else "b" * 40
    )
    built = []

    def build(root, name, revision, *args):
        built.append(name)
        return root / "new-nmr.whl", {"channel": "latest", "revision": revision, "version": "0.2.0"}

    monkeypatch.setattr(updates, "_build", build)
    updates.update_scientific(
        workspace,
        {"spectrochempy": {"channel": "latest"}, "spectrochempy-nmr": {"channel": "latest"}},
        uv="uv",
        emit=lambda text: None,
    )
    assert built == ["spectrochempy-nmr"]
    assert "spectrochempy==1.0.0" in (workspace / "checks/scientific-constraints.txt").read_text()
    install = next(call for call in calls if "install" in call and "--dry-run" not in call)
    upgrades = [
        install[index + 1] for index, value in enumerate(install) if value == "--upgrade-package"
    ]
    reinstalls = [
        install[index + 1] for index, value in enumerate(install) if value == "--reinstall-package"
    ]
    assert upgrades == reinstalls == ["spectrochempy-nmr"]
    record = json.loads((workspace / core.MARKER).read_text())["scientific_channels"][
        "spectrochempy"
    ]
    assert record["revision"] == "a" * 40 and record["version"] == "1.0.0"


def test_snapshot_failure_prevents_install(workspace, monkeypatch):
    calls, snapshots, restores = configure_transaction(workspace, monkeypatch)

    def fail(*args, **kwargs):
        raise OSError("snapshot unavailable")

    monkeypatch.setattr("scpy_installer.recovery.create_snapshot", fail)
    with pytest.raises(OSError, match="snapshot unavailable"):
        updates.update_scientific(workspace, {"spectrochempy-nmr": {"channel": "stable"}}, uv="/unused")
    assert any("install" in call and "--dry-run" in call for call in calls)
    assert not any("install" in call and "--dry-run" not in call for call in calls)
    assert not snapshots and not restores
    assert not (workspace / ".connectors-install.lock").exists()


def test_update_replaces_hardlinked_metadata_without_overwriting_user_file(workspace, monkeypatch):
    import os

    user = workspace / "workspace" / "user-file"
    user.parent.mkdir(exist_ok=True)
    user.write_bytes(b"keep user bytes")
    os.link(user, workspace / "requirements-installed.txt")
    configure_transaction(workspace, monkeypatch)
    updates.update_scientific(workspace, {"spectrochempy-nmr": {"channel": "stable"}}, uv="/unused")
    assert user.read_bytes() == b"keep user bytes"
    assert (workspace / "requirements-installed.txt").read_bytes() != user.read_bytes()


def test_dry_run_constraints_never_overwrite_linked_user_file(workspace, tmp_path, monkeypatch):
    import os

    user = tmp_path / "outside-installation"
    user.write_bytes(b"untouched user bytes")
    os.link(user, workspace / "checks/scientific-constraints.txt")
    _, snapshots, _ = configure_transaction(workspace, monkeypatch)

    class DryRun:
        def run_command(self, command, env, **kwargs):
            assert "--dry-run" in command
            raise RuntimeError("intentional dry run failure")

    monkeypatch.setattr(updates, "CommandRunner", lambda *args, **kwargs: DryRun())
    with pytest.raises(RuntimeError, match="intentional dry run failure"):
        updates.update_scientific(workspace, {"spectrochempy-nmr": {"channel": "stable"}}, uv="/unused")
    assert not snapshots
    assert user.read_bytes() == b"untouched user bytes"


def test_update_rejects_linked_operation_log_without_appending(workspace, tmp_path, monkeypatch):
    import os

    user = tmp_path / "outside-installation"
    user.write_bytes(b"untouched user bytes")
    os.link(user, workspace / "logs/scientific-updates.log")
    calls, snapshots, _ = configure_transaction(workspace, monkeypatch)
    with pytest.raises(ValueError, match="unsupported hard link"):
        updates.update_scientific(workspace, {"spectrochempy-nmr": {"channel": "stable"}}, uv="/unused")
    assert not calls and not snapshots
    assert user.read_bytes() == b"untouched user bytes"


@pytest.mark.parametrize("secondary", ["cleanup", "progress"])
def test_interrupt_after_automatic_restore_preserves_original_failure(workspace, monkeypatch, secondary):
    from scpy_installer import recovery

    create = recovery.create_snapshot
    restore = recovery.restore_snapshot
    calls, _, _ = configure_transaction(workspace, monkeypatch)
    monkeypatch.setattr(recovery, "create_snapshot", create)
    monkeypatch.setattr(recovery, "restore_snapshot", restore)
    version = workspace / "env/version"
    version.write_bytes(b"current")
    verified = []

    class UpdateFailure:
        def run_command(self, command, env, **kwargs):
            calls.append([str(part) for part in command])
            if "install" in command and "--dry-run" not in command:
                version.write_bytes(b"broken update")
                raise RuntimeError("primary update error")

    def verify(root, emit, uv):
        assert version.read_bytes() == b"current"
        verified.append(root)

    def interrupted_cleanup(path):
        assert path.name.startswith(".r-")
        assert not (workspace / recovery.LOCK / recovery.JOURNAL).exists()
        raise KeyboardInterrupt

    monkeypatch.setattr(updates, "CommandRunner", lambda *args, **kwargs: UpdateFailure())
    monkeypatch.setattr(recovery, "_verify_restored", verify)
    def emit(message):
        if secondary == "progress" and message.startswith("Previous software restored"):
            raise KeyboardInterrupt

    if secondary == "cleanup":
        monkeypatch.setattr(recovery.fs, "remove_tree", interrupted_cleanup)
    with pytest.raises(RuntimeError, match="primary update error"):
        updates.update_scientific(workspace, {"spectrochempy-nmr": {"channel": "stable"}}, uv="/unused", emit=emit)
    assert verified == [workspace]
    assert not (workspace / recovery.LOCK).exists()
