"""Desktop delegates to established workspace services and restart protections."""

import json

import pytest

from scpy_installer import core, desktop_backend, desktop_settings as settings, restart


@pytest.fixture
def workspace(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "workspace").mkdir()
    (root / core.MARKER).write_text(json.dumps({"kind": core.KIND, "id": "a" * 32, "root": str(root), "status": "ready"}))
    return root


def test_overview_survives_missing_environment_and_preserves_studies(workspace, monkeypatch):
    study = workspace / "workspace/study.txt"
    study.write_text("keep")
    def missing(*a, **k):
        raise FileNotFoundError("scientific Python missing")
    monkeypatch.setattr(settings, "inspect_extensions", missing)
    result = settings.execute(workspace, "overview")
    assert result["inventory_error"]
    assert result["snapshots"] == []
    assert study.read_text() == "keep"


def test_preferences_use_revision_service_without_probing_or_restarting_server(workspace, monkeypatch):
    monkeypatch.setattr(settings, "_session_servers", lambda root: pytest.fail("preferences never restart a kernel"))
    expected = {"datadir": "/data", "csv_delimiter": ";", "revision": "snapshot"}
    monkeypatch.setattr(settings.preferences, "read_preferences", lambda root: expected)
    calls = []
    monkeypatch.setattr(settings.preferences, "save_preferences", lambda root, values, revision: calls.append((root, values, revision)) or expected)
    assert settings.execute(workspace, "preferences") == expected
    selected = {"datadir": "/data", "csv_delimiter": ";"}
    assert settings.execute(workspace, "preferences-save", {"values": selected, "revision": "snapshot"}) == expected
    assert calls == [(workspace, selected, "snapshot")]


def test_plugin_only_channel_selection_reaches_guarded_service_unchanged(workspace, monkeypatch):
    server = {"port": 9123}
    probes = iter([[server], []])
    monkeypatch.setattr(settings, "_session_servers", lambda root: next(probes, []))
    selections = {"spectrochempy-nmr": {"channel": "rc"}}
    calls = []
    monkeypatch.setattr(settings.scientific_updates, "update_scientific", lambda root, choices, **kwargs: calls.append((choices, kwargs["auto_update_latest"])))
    def guarded(root, operation, servers, **kwargs):
        assert root == workspace
        assert servers == [server]
        assert kwargs["save_mode"] == "manual"
        assert kwargs["desktop"] is True
        operation()
    monkeypatch.setattr(settings, "apply_change", guarded)
    settings.execute(workspace, "scientific", {"selections": selections, "automatic": False}, save_mode="manual")
    assert calls == [(selections, False)]


def test_running_server_requires_explicit_save_choice_before_software_change(workspace, monkeypatch):
    monkeypatch.setattr(settings, "_session_servers", lambda root: [{"port": 9123}])
    monkeypatch.setattr(settings.scientific_updates, "update_scientific", lambda *a, **k: pytest.fail("must not change packages"))
    with pytest.raises(ValueError, match="Choose whether to save"):
        settings.execute(workspace, "scientific", {"selections": {"spectrochempy": {"channel": "stable"}}})


def test_startup_skips_stable_or_opted_out_workspaces_without_server_or_network_probe(workspace, monkeypatch):
    monkeypatch.setattr(settings, "_session_servers", lambda root: pytest.fail("no Latest component to update"))
    assert settings.execute(workspace, "startup") == {"message": ""}
    marker = workspace / core.MARKER
    manifest = json.loads(marker.read_text())
    manifest.update(auto_update_latest=False, scientific_channels={"spectrochempy": {"channel": "latest"}})
    marker.write_text(json.dumps(manifest))
    assert settings.execute(workspace, "startup") == {"message": ""}


def test_startup_defers_latest_for_running_session_without_querying_network(workspace, monkeypatch):
    marker = workspace / core.MARKER
    manifest = json.loads(marker.read_text())
    manifest["scientific_channels"] = {"spectrochempy": {"channel": "latest"}}
    marker.write_text(json.dumps(manifest))
    monkeypatch.setattr(settings, "_session_servers", lambda root: [{"port": 9123}])
    monkeypatch.setattr(settings.scientific_updates, "check_updates", lambda *a, **k: pytest.fail("defer while running"))
    assert "deferred" in settings.execute(workspace, "startup")["message"]


def test_uninstall_refuses_ambiguous_live_server_before_touching_software(workspace, monkeypatch):
    def ambiguous(*a):
        raise core.DesktopCompatibilityError("Retained server record")
    monkeypatch.setattr(settings, "_session_servers", ambiguous)
    monkeypatch.setattr(core, "uninstall", lambda root: pytest.fail("must preserve environment"))
    with pytest.raises(core.DesktopCompatibilityError):
        settings.execute(workspace, "uninstall")


def test_restore_validates_workspace_owned_snapshot_before_changing_software(workspace, monkeypatch):
    monkeypatch.setattr(settings, "_session_servers", lambda root: [])
    monkeypatch.setattr(settings, "apply_change", lambda *a, **k: pytest.fail("unknown snapshot"))
    with pytest.raises(ValueError, match="belonging to this workspace"):
        settings.execute(workspace, "restore", {"id": "../other"})


def test_settings_protocol_emits_progress_then_result(workspace, monkeypatch, capsys):
    import io
    import sys
    monkeypatch.setattr(sys, "argv", ["desktop_backend", "settings", str(workspace)])
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"action": "overview", "values": {}})))
    def execute(root, action, values, **kwargs):
        kwargs["emit"]("Reading workspace")
        assert root == workspace and action == "overview"
        return {"status": "ready"}
    monkeypatch.setattr(settings, "execute", execute)
    assert desktop_backend.main() == 0
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert lines == [{"event": "progress", "text": "Reading workspace"}, {"ok": True, "result": {"status": "ready"}}]


def test_stop_refuses_requested_server_with_retained_unreachable_record(workspace, monkeypatch):
    record = workspace / "jpserver-1234.json"
    record.write_text("{}")
    monkeypatch.setattr(restart, "running_servers", lambda root: [])
    monkeypatch.setattr(restart, "_bridge_request", lambda *a, **k: pytest.fail("unreachable server cannot confirm"))
    with pytest.raises(restart.StopFailure, match="cannot confirm shutdown"):
        restart.stop_servers(workspace, [{"runtime": str(record), "port": 9123}], tickets={9123: {"ticket": "verified"}})
    assert record.is_file()


@pytest.mark.parametrize("channel,extra,expected", [
    ("stable", {}, {}), ("rc", {}, {"scp_channel": "rc"}),
    ("latest", {}, {"scp_channel": "latest", "scp_github": "master"}),
    ("pinned", {"version": "1.4.0"}, {"scp_version": "1.4.0"}),
    ("source", {"source": "/local/source"}, {"scp_source": "/local/source"}),
    ("github", {"ref": "branch"}, {"scp_github": "branch"}),
])
def test_workspace_creation_reuses_installer_source_selection(workspace, monkeypatch, channel, extra, expected):
    calls = []
    class Installer:
        def __init__(self, root, **kwargs):
            calls.append((root, {key: value for key, value in kwargs.items() if key.startswith("scp_") and value is not None}))
        def run(self):
            return workspace
    monkeypatch.setattr(core, "Installer", Installer)
    assert settings.execute(workspace, "install", {"channel": channel, **extra}) == {"root": str(workspace)}
    assert calls == [(workspace, expected)]


def test_startup_updates_only_saved_latest_components_when_stopped(workspace, monkeypatch):
    marker = workspace / core.MARKER
    manifest = json.loads(marker.read_text())
    manifest["scientific_channels"] = {"spectrochempy-nmr": {"channel": "latest"}, "spectrochempy": {"channel": "pinned", "version": "1.4.0"}}
    marker.write_text(json.dumps(manifest))
    monkeypatch.setattr(settings, "_session_servers", lambda root: [])
    monkeypatch.setattr(settings.scientific_updates, "check_updates", lambda root, selected, **kw: {"components": [{"package": key, "channel": value["channel"], "needs_update": True} for key, value in selected.items()]})
    updated = []
    monkeypatch.setattr(settings.scientific_updates, "update_scientific", lambda root, selected, **kw: updated.append(selected))
    assert settings.execute(workspace, "startup")["changed"] is True
    assert updated == [{"spectrochempy-nmr": {"channel": "latest"}}]



def test_reachable_plus_unreachable_server_record_blocks_settings_before_mutation(workspace, monkeypatch):
    runtime = workspace / "config/runtime"
    runtime.mkdir(parents=True)
    reachable = runtime / "jpserver-100.json"
    ambiguous = runtime / "jpserver-200.json"
    reachable.write_text("{}")
    ambiguous.write_text("{}")
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: [{"port": 9123, "runtime": str(reachable)}])
    monkeypatch.setattr(settings, "apply_change", lambda *a, **k: pytest.fail("must not even stop part of an ambiguous workspace"))
    with pytest.raises(core.DesktopCompatibilityError, match="cannot confirm its state"):
        settings.execute(workspace, "scientific", {"selections": {"spectrochempy": {"channel": "stable"}}}, save_mode="save")


def test_late_ambiguous_record_after_stopping_blocks_mutation(workspace, monkeypatch):
    calls = []
    def probes(root):
        calls.append("probe")
        if len(calls) > 1:
            raise core.DesktopCompatibilityError("Late retained record cannot confirm its state")
        return []
    monkeypatch.setattr(settings, "_session_servers", probes)
    monkeypatch.setattr(settings.scientific_updates, "update_scientific", lambda *a, **k: pytest.fail("late ambiguity must block mutation"))
    with pytest.raises(core.DesktopCompatibilityError, match="Late retained record"):
        settings.execute(workspace, "scientific", {"selections": {"spectrochempy": {"channel": "stable"}}})
    assert calls == ["probe", "probe"]


@pytest.mark.parametrize("message", [
    "A notebook is still executing. Wait for it to finish before restarting.",
    "No supported terminal was found. Open a JupyterLab terminal and use the command shown here.",
])
def test_operational_failure_explanation_reaches_home_and_log(workspace, monkeypatch, capsys, message):
    import io
    import sys
    monkeypatch.setattr(sys, "argv", ["desktop_backend", "settings", str(workspace)])
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"action": "login", "values": {}})))
    def fail(*a, **k):
        raise RuntimeError(message)
    monkeypatch.setattr(settings, "execute", fail)
    assert desktop_backend.main() == 1
    captured = capsys.readouterr()
    assert json.loads(captured.out)["error"] == message
    assert message in captured.err
    assert "test_desktop_settings.py:" in captured.err


def test_operational_diagnostics_redact_credentials_in_home_and_log(workspace, monkeypatch, capsys):
    import io
    import sys
    monkeypatch.setattr(sys, "argv", ["desktop_backend", "settings", str(workspace)])
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"action": "scientific", "values": {}})))
    secrets = ["url-secret", "auth-secret", "cookie-secret", "password-secret", "api-secret", "sk-example123456789"]
    def fail(*a, **k):
        raise RuntimeError("Safe restart preparation was not confirmed: retry after waiting.\n"
                           "http://user:url-secret@127.0.0.1:8888/lab?token=url-secret\n"
                           "Authorization: Bearer auth-secret\nCookie: session=cookie-secret\n"
                           "password='password-secret' api_key=api-secret sk-example123456789")
    monkeypatch.setattr(settings, "execute", fail)
    assert desktop_backend.main() == 1
    captured = capsys.readouterr()
    assert "retry after waiting" in json.loads(captured.out)["error"]
    for secret in secrets:
        assert secret not in captured.out + captured.err


def test_unexpected_settings_failure_keeps_safe_frame_context_without_raw_arguments(workspace, monkeypatch, capsys):
    import io
    import sys
    monkeypatch.setattr(sys, "argv", ["desktop_backend", "settings", str(workspace)])
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"action": "overview", "values": {}})))
    def unexpected_failure(*a, **k):
        raise KeyError("arbitrary-account-secret")
    monkeypatch.setattr(settings, "execute", unexpected_failure)
    assert desktop_backend.main() == 1
    captured = capsys.readouterr()
    assert "workspace-management.log" in json.loads(captured.out)["error"]
    assert "KeyError" in captured.err and "unexpected_failure" in captured.err
    assert "test_desktop_settings.py:" in captured.err
    assert "arbitrary-account-secret" not in captured.out + captured.err


def test_native_interface_install_requires_existing_restart_choice(workspace, monkeypatch):
    calls = []
    probes = iter([[{"port": 9123}], []])
    monkeypatch.setattr(settings, "_session_servers", lambda root: next(probes, []))
    monkeypatch.setattr(core, "configure_existing", lambda root, names, **kw: calls.append((names, kw["interface_only"])))
    def apply(root, operation, servers, **kw):
        assert kw["save_mode"] == "manual"
        assert servers == [{"port": 9123}]
        operation()
    monkeypatch.setattr(settings, "apply_change", apply)
    settings.execute(workspace, "ai-interface", save_mode="manual")
    assert calls == [([], True)]
