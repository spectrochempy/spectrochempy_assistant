import io
import json
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

from scpy_installer import core, desktop_backend, recovery, study_files


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(desktop_backend, "_bridge_request", lambda *a, **k: {"desktop": True})
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "workspace").mkdir()
    (root / core.MARKER).write_text(json.dumps({
        "kind": core.KIND, "id": "a" * 32, "root": str(root), "status": "ready",
    }))
    (root / "start.py").write_text('parser.add_argument("--desktop")')
    return root


@pytest.mark.parametrize("linked", [False, True])
def test_study_options_preserve_external_measurements_and_language(workspace, tmp_path, monkeypatch, capsys, linked):
    from scpy_installer import studies

    external = tmp_path / "Original measurements é"
    external.mkdir()
    original = external / "raw.txt"
    original.write_bytes(b"unique input\n")
    monkeypatch.setattr(studies, "inspect_extensions", lambda *a, **k: {"packages": [], "plugins": []})
    monkeypatch.setattr(sys, "argv", ["desktop_backend", "create", str(workspace), "--title", "Étude",
                                     "--language", "fr", "--data-dir", str(external),
                                     *([] if linked else ["--no-data-link"])])
    assert desktop_backend.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["ok"]
    folder = workspace / "workspace/studies" / result["result"]["study"]
    assert (folder / "study.json").is_file()
    assert original.read_bytes() == b"unique input\n"
    assert (folder / "data").exists() is linked
    if linked:
        assert (folder / "data/raw.txt").read_bytes() == original.read_bytes()
    assert '"language": "fr"' in (folder / "study.json").read_text()


def test_desktop_project_evidence_pages_saved_references(workspace, monkeypatch, capsys):
    study = study_files.create_study_files(workspace / "workspace", "PCA", [])
    metadata = study / "study.json"
    saved = json.loads(metadata.read_text())
    metadata.write_text(json.dumps({**saved, "project": {
        "trials": [{"id": f"{number:032x}", "sha256": "a" * 64} for number in range(21)],
    }}))
    original = metadata.read_bytes()
    scope = ["--study", "studies/pca", "--study-id", saved["id"]]
    monkeypatch.setattr(sys, "argv", ["desktop_backend", "agent-context", str(workspace), *scope, "--include-project"])
    assert desktop_backend.main() == 0
    header = json.loads(capsys.readouterr().out)["result"]["project"]
    assert header["trials"]["total"] == 21 and header["trials"]["next_offset"] == 20
    monkeypatch.setattr(sys, "argv", ["desktop_backend", "agent-project", str(workspace), *scope])
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({
        "kind": "trial", "offset": header["trials"]["next_offset"], "project_revision": header["project_revision"],
    })))
    assert desktop_backend.main() == 0
    page = json.loads(capsys.readouterr().out)["result"]
    assert page["records"] == [{"id": "0" * 32, "archive_sha256": "a" * 64}]
    assert page["next_offset"] is None and metadata.read_bytes() == original


def test_open_resolves_metadata_without_reloading_or_editing(workspace, monkeypatch):
    study = study_files.create_study_files(workspace / "workspace", "Existing", [])
    notebook = study / "custom-notebook.ipynb"
    (study / "existing.ipynb").rename(notebook)
    metadata = json.loads((study / "study.json").read_text())
    metadata["notebook"] = notebook.name
    (study / "study.json").write_text(json.dumps(metadata))
    original = notebook.read_bytes()
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: [{"port": 9123, "token": "private"}])
    monkeypatch.setattr(desktop_backend, "launch", lambda *a, **k: pytest.fail("must reuse the live server"))
    result = desktop_backend.open_study(workspace, study.name)
    assert result["notebook"] == "studies/existing/custom-notebook.ipynb"
    assert result["study_id"] == metadata["id"]
    assert result["url"] == "http://127.0.0.1:9123/lab?token=private"
    assert notebook.read_bytes() == original


def test_outside_study_is_rejected_before_server_access(workspace, monkeypatch):
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: pytest.fail("no server access"))
    with pytest.raises((ValueError, FileNotFoundError)):
        desktop_backend.open_study(workspace, "../../outside")


def test_ambiguous_live_servers_are_not_chosen_silently(workspace, monkeypatch):
    study = study_files.create_study_files(workspace / "workspace", "Existing", [])
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: [{"port": 1}, {"port": 2}])
    with pytest.raises(ValueError, match="Several servers"):
        desktop_backend.open_study(workspace, study.name)


@pytest.mark.parametrize("event", ["inventory finished", "server ready", "busy", "recovery started"])
def test_open_waits_only_for_a_transient_workspace_lock(workspace, monkeypatch, event):
    lock = recovery.take_lock(workspace)
    elapsed = 0.0
    servers = []
    launched = []

    def sleep(delay):
        nonlocal elapsed
        elapsed += delay
        if event == "inventory finished":
            recovery.release_lock(lock)
        elif event == "server ready":
            recovery.release_lock(lock)
            servers.append({"port": 9123, "token": "private"})
        elif event == "recovery started":
            recovery.begin_recovery(lock, "test", "restore")

    def launch(root, **kwargs):
        startup_lock = recovery.take_lock(root)
        launched.append(kwargs)
        recovery.release_lock(startup_lock)

    monkeypatch.setattr(desktop_backend, "time", SimpleNamespace(
        monotonic=lambda: elapsed, time=lambda: elapsed, sleep=sleep,
    ))
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: servers)
    monkeypatch.setattr(desktop_backend, "launch", launch)
    monkeypatch.setattr(desktop_backend, "wait_for_jupyter",
                        lambda *args: servers.append({"port": 9123, "token": "private"}))

    if event == "busy":
        with pytest.raises(core.DesktopCompatibilityError, match="already running"):
            desktop_backend.open_study(workspace)
        assert elapsed == 5
        assert lock.is_dir()
    elif event == "recovery started":
        with pytest.raises(recovery.RecoveryRequired):
            desktop_backend.open_study(workspace)
        assert (lock / recovery.JOURNAL).is_file()
    else:
        assert desktop_backend.open_study(workspace)["port"] == 9123
        assert not lock.exists()
    assert 0 < elapsed <= 5
    assert len(launched) == (1 if event == "inventory finished" else 0)


def test_stop_requires_explicit_choice_and_guarded_ticket(monkeypatch, tmp_path):
    servers = [{"port": 9123, "token": "private"}]
    probes = iter([servers, []])
    monkeypatch.setattr(desktop_backend, "_session_servers", lambda root: next(probes, []))
    calls = []
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: servers)
    monkeypatch.setattr(desktop_backend, "save_before_restart", lambda items, **kw: calls.append((items, kw["save"])) or {9123: {"ticket": "verified"}})
    monkeypatch.setattr(desktop_backend, "stop_servers", lambda root, items, **kw: calls.append(kw["tickets"]))
    with pytest.raises(ValueError):
        desktop_backend.stop_workspace(tmp_path, None)
    assert calls == []
    assert desktop_backend.stop_workspace(tmp_path, "manual") == {"stopped": True, "had_server": True}
    assert calls == [(servers, False), {9123: {"ticket": "verified"}}]


def test_failed_stop_cancels_checkpoint_and_propagates(monkeypatch, tmp_path):
    server = {"port": 9123, "token": "private"}
    cancelled = []
    monkeypatch.setattr(desktop_backend, "_session_servers", lambda root: [server])
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: [server])
    monkeypatch.setattr(desktop_backend, "save_before_restart", lambda *a, **k: {9123: {"ticket": "verified"}})
    def fail(*args, **kwargs):
        raise RuntimeError("late browser invalidated ticket")
    monkeypatch.setattr(desktop_backend, "stop_servers", fail)
    monkeypatch.setattr(desktop_backend, "_bridge_request", lambda item, action: cancelled.append((item, action)))
    with pytest.raises(RuntimeError, match="late browser"):
        desktop_backend.stop_workspace(tmp_path, "save")
    assert cancelled == [(server, "cancel")]


def test_status_preserves_missing_environment_and_studies(workspace, monkeypatch):
    study_files.create_study_files(workspace / "workspace", "Existing", [])
    def missing(*args, **kwargs):
        raise FileNotFoundError("missing scientific Python")
    monkeypatch.setattr(desktop_backend, "inspect_extensions", missing)
    result = desktop_backend.workspace_status(workspace)
    assert result["studies"] == [{"name": "existing", "title": "Existing"}]
    assert result["inventory_error"]


def test_ordinary_browser_server_is_not_restarted_for_desktop(workspace, monkeypatch):
    study = study_files.create_study_files(workspace / "workspace", "Existing", [])
    original = (workspace / "start.py").read_bytes()
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: [{"port": 9123, "token": "private"}])
    monkeypatch.setattr(desktop_backend, "_bridge_request", lambda *a, **k: {"protocol": 7})
    monkeypatch.setattr(desktop_backend, "launch", lambda *a, **k: pytest.fail("must not restart a working server"))
    with pytest.raises(core.DesktopCompatibilityError, match="Save your work and close JupyterLab"):
        desktop_backend.open_study(workspace, study.name)
    assert (workspace / "start.py").read_bytes() == original


def test_home_receives_actionable_compatibility_error_without_raw_exception(tmp_path, monkeypatch, capsys):
    import sys
    monkeypatch.setattr(sys, "argv", ["desktop_backend", "open", str(tmp_path), "--study", "example"])
    def fail(*a):
        raise core.DesktopCompatibilityError("Close the browser session before retrying.")
    monkeypatch.setattr(desktop_backend, "open_study", fail)
    assert desktop_backend.main() == 1
    assert json.loads(capsys.readouterr().out)["error"] == "Close the browser session before retrying."
    def unexpected(*a):
        raise RuntimeError("private token value")
    monkeypatch.setattr(desktop_backend, "open_study", unexpected)
    assert desktop_backend.main() == 1
    assert "private token value" not in capsys.readouterr().out



def test_already_stopped_server_needs_no_browser_or_save_confirmation(workspace, monkeypatch):
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: [])
    monkeypatch.setattr(desktop_backend, "save_before_restart", lambda *a, **k: pytest.fail("no server can confirm saving"))
    assert desktop_backend.session_state(workspace) == {"running": False}
    assert desktop_backend.stop_workspace(workspace, "save") == {"stopped": True, "had_server": False}


def test_unreachable_server_record_does_not_authorize_unchecked_quit(workspace, monkeypatch):
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: [])
    runtime = workspace / "config/runtime"
    runtime.mkdir(parents=True)
    (runtime / "jpserver-1234.json").write_text("{}")
    with pytest.raises(core.DesktopCompatibilityError, match="cannot confirm its state"):
        desktop_backend.session_state(workspace)


def test_mcp_record_is_not_a_live_jupyterlab_server(workspace, monkeypatch):
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: [])
    runtime = workspace / "config/runtime"
    runtime.mkdir(parents=True)
    (runtime / "jpserver-mcp-1234.json").write_text("{}")
    assert desktop_backend.session_state(workspace) == {"running": False}


@pytest.mark.parametrize("retained_record", [False, True])
def test_save_race_distinguishes_shutdown_from_unreachable_server(workspace, monkeypatch, retained_record):
    runtime = workspace / "config/runtime"
    runtime.mkdir(parents=True)
    record = runtime / "jpserver-1234.json"
    if retained_record:
        record.write_text("{}")
    calls = []
    server = {"port": 9123, "token": "private", "runtime": str(record)}
    replies = iter([[server], []])
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: next(replies, []))
    def interrupted(*a, **k):
        calls.append("save attempted")
        raise RuntimeError("server disconnected during saving")
    monkeypatch.setattr(desktop_backend, "save_before_restart", interrupted)
    monkeypatch.setattr(desktop_backend, "stop_servers", lambda *a, **k: pytest.fail("must not stop after failed saving"))
    if retained_record:
        with pytest.raises(core.DesktopCompatibilityError, match="cannot confirm its state"):
            desktop_backend.stop_workspace(workspace, "save")
    else:
        assert desktop_backend.stop_workspace(workspace, "save") == {"stopped": True, "had_server": False}
    assert calls == ["save attempted"]


@pytest.mark.parametrize("retained_record", [False, True])
def test_server_disappearance_after_preparation_is_reconciled(workspace, monkeypatch, retained_record):
    from scpy_installer import restart
    runtime = workspace / "config/runtime"
    runtime.mkdir(parents=True)
    record = runtime / "jpserver-1234.json"
    if retained_record:
        record.write_text("{}")
    server = {"port": 9123, "token": "private", "runtime": str(record)}
    probes = iter([[server], []])
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: next(probes, []))
    monkeypatch.setattr(desktop_backend, "save_before_restart", lambda *a, **k: {9123: {"ticket": "verified"}})
    monkeypatch.setattr(restart, "running_servers", lambda root: [])
    monkeypatch.setattr(desktop_backend, "_bridge_request", lambda *a, **k: {})
    if retained_record:
        with pytest.raises(core.DesktopCompatibilityError, match="cannot confirm its state"):
            desktop_backend.stop_workspace(workspace, "save")
    else:
        assert desktop_backend.stop_workspace(workspace, "save") == {"stopped": True, "had_server": True}


@pytest.mark.parametrize("retained_record", [False, True])
def test_guarded_stop_failure_is_reconciled_with_actual_shutdown(workspace, monkeypatch, retained_record):
    from scpy_installer.restart import StopFailure
    runtime = workspace / "config/runtime"
    runtime.mkdir(parents=True)
    record = runtime / "jpserver-1234.json"
    if retained_record:
        record.write_text("{}")
    server = {"port": 9123, "token": "private", "runtime": str(record)}
    probes = iter([[server], []])
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: next(probes, []))
    monkeypatch.setattr(desktop_backend, "save_before_restart", lambda *a, **k: {9123: {"ticket": "verified"}})
    def interrupted(*a, **k):
        raise StopFailure("Connection refused", [])
    monkeypatch.setattr(desktop_backend, "stop_servers", interrupted)
    monkeypatch.setattr(desktop_backend, "_bridge_request", lambda *a, **k: {})
    if retained_record:
        with pytest.raises(core.DesktopCompatibilityError, match="cannot confirm its state"):
            desktop_backend.stop_workspace(workspace, "save")
    else:
        assert desktop_backend.stop_workspace(workspace, "save") == {"stopped": True, "had_server": True}



def test_reachable_server_does_not_hide_another_unreachable_runtime_record(workspace, monkeypatch):
    runtime = workspace / "config/runtime"
    runtime.mkdir(parents=True)
    first = runtime / "jpserver-100.json"
    second = runtime / "jpserver-200.json"
    first.write_text("{}")
    second.write_text("{}")
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: [{"port": 9123, "runtime": str(first)}])
    with pytest.raises(core.DesktopCompatibilityError, match="cannot confirm its state"):
        desktop_backend.session_state(workspace)
    second.unlink()
    assert desktop_backend.session_state(workspace) == {"running": True}


@pytest.mark.skipif(os.name != "posix", reason="POSIX non-signalling process probe")
def test_exited_process_record_allows_quit_without_saving_or_deleting(workspace, monkeypatch):
    process = subprocess.Popen([sys.executable, "-c", "pass"])
    assert process.wait(timeout=10) == 0
    runtime = workspace / "config/runtime"
    runtime.mkdir(parents=True)
    record = runtime / f"jpserver-{process.pid}.json"
    original = json.dumps({"pid": process.pid, "token": "private"})
    record.write_text(original)
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: [])
    monkeypatch.setattr(desktop_backend, "save_before_restart", lambda *a, **k: pytest.fail("no live server"))
    assert desktop_backend.session_state(workspace) == {"running": False}
    assert desktop_backend.stop_workspace(workspace, "manual") == {"stopped": True, "had_server": False}
    assert record.read_text() == original


@pytest.mark.skipif(os.name != "posix", reason="POSIX non-signalling process probe")
def test_live_process_with_unreachable_api_remains_blocked(workspace, monkeypatch):
    runtime = workspace / "config/runtime"
    runtime.mkdir(parents=True)
    (runtime / f"jpserver-{os.getpid()}.json").write_text(json.dumps({"pid": os.getpid()}))
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: [])
    with pytest.raises(core.DesktopCompatibilityError, match="cannot confirm its state"):
        desktop_backend.session_state(workspace)


@pytest.mark.parametrize("contents", ["invalid", "[]", "{}", '{"pid":true}', '{"pid":0}', '{"pid":-1}', '{"pid":99}'])
def test_invalid_or_mismatched_runtime_identity_never_authorizes_mutation(tmp_path, monkeypatch, contents):
    record = tmp_path / "jpserver-1234.json"
    record.write_text(contents)
    monkeypatch.setattr(desktop_backend.os, "kill", lambda *a: pytest.fail("untrusted PID"))
    assert not desktop_backend._record_process_exited(record)


@pytest.mark.skipif(os.name != "posix", reason="POSIX non-signalling process probe")
@pytest.mark.parametrize("error", [PermissionError, OverflowError, OSError])
def test_process_probe_failure_remains_ambiguous(tmp_path, monkeypatch, error):
    record = tmp_path / "jpserver-1234.json"
    record.write_text('{"pid":1234}')
    def fail(*args):
        raise error()
    monkeypatch.setattr(desktop_backend.os, "kill", fail)
    assert not desktop_backend._record_process_exited(record)


def test_non_posix_probe_never_uses_kill(tmp_path, monkeypatch):
    record = tmp_path / "jpserver-1234.json"
    record.write_text('{"pid":1234}')
    monkeypatch.setattr(desktop_backend.os, "name", "nt")
    monkeypatch.setattr(desktop_backend.os, "kill", lambda *a: pytest.fail("unsafe on Windows"))
    assert not desktop_backend._record_process_exited(record)


def test_recovery_probe_distinguishes_pending_complete_missing_without_exporting_drafts(workspace):
    key = 'a' * 32
    assert desktop_backend.recovery_state(workspace, key) == {'status': 'missing'}
    folder = workspace / 'config/runtime/scpy-restart'
    folder.mkdir(parents=True)
    record = folder / (key + '.json')
    original = json.dumps({'owner': 'scientist', 'inputs': {'chat': {'value': 'private draft'}}})
    record.write_text(original)
    assert desktop_backend.recovery_state(workspace, key) == {'status': 'pending'}
    assert record.read_text() == original
    record.write_text(json.dumps({'owner': 'scientist', 'inputs': {}, 'consumed': True}))
    assert desktop_backend.recovery_state(workspace, key) == {'status': 'complete'}
    assert record.exists()
    record.write_text('broken')
    with pytest.raises(core.DesktopCompatibilityError, match='cannot be read'):
        desktop_backend.recovery_state(workspace, key)
    with pytest.raises(core.DesktopCompatibilityError, match='Invalid draft'):
        desktop_backend.recovery_state(workspace, '../outside')


def test_open_settings_without_a_study_reuses_server_without_creating_files(workspace, monkeypatch):
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: [{"port": 9123, "token": "private"}])
    monkeypatch.setattr(desktop_backend, "launch", lambda *a, **k: pytest.fail("must reuse live server"))
    result = desktop_backend.open_study(workspace)
    assert result["notebook"] is None and result["study"] is None
    assert not list((workspace / "workspace").iterdir())


def test_legacy_chat_server_requires_safe_restart_before_attachment(workspace, monkeypatch):
    marker = workspace / core.MARKER
    manifest = json.loads(marker.read_text())
    manifest["ai"] = True
    marker.write_text(json.dumps(manifest))
    monkeypatch.setattr(desktop_backend, "running_servers", lambda root: [{"port": 9123, "token": "private"}])
    monkeypatch.setattr(desktop_backend, "launch", lambda *a, **k: pytest.fail("must let the user close the running server"))
    with pytest.raises(core.DesktopCompatibilityError, match="former integrated chat"):
        desktop_backend.open_study(workspace)
    monkeypatch.setattr(desktop_backend, "_bridge_request", lambda *a, **k: {
        "desktop": True, "integrated_chat_retired": True,
    })
    assert desktop_backend.open_study(workspace)["port"] == 9123


def test_agent_workspace_diagnostics_keep_plugin_locations_private(workspace, monkeypatch):
    monkeypatch.setattr(desktop_backend, "inspect_extensions", lambda *args, **kwargs: {
        "packages": [{"name": "JupyterLab", "version": "4.5.0"},
                     {"name": "SpectroChemPy", "version": "1.5.0rc2"}],
        "plugins": [{"id": "scientific-plugin", "name": "scientific", "version": "1.0", "path": "/private/source"}],
    })
    result = desktop_backend.agent_workspace_diagnostics(workspace)
    assert result["versions"] == {"jupyterlab": "4.5.0", "spectrochempy": "1.5.0rc2"}
    assert result["incompatibilities"] == [{"package": "jupyterlab", "required": ">=4.6,<5", "installed": "4.5.0"}]
    assert result["plugins"] == [{"id": "scientific-plugin", "name": "scientific", "version": "1.0"}]


def test_home_lists_studies_without_launching_inventory(workspace, monkeypatch):
    study_files.create_study_files(workspace / "workspace", "Trial", [])
    marker = workspace / core.MARKER
    manifest = json.loads(marker.read_text())
    manifest["scientific_channels"] = {"spectrochempy": {"channel": "latest"}}
    monkeypatch.setattr(desktop_backend, "inspect_extensions", lambda *a, **k: pytest.fail("blocking inventory"))
    for enabled in (True, False):
        marker.write_text(json.dumps({**manifest, "auto_update_latest": enabled}))
        home = desktop_backend.workspace_status(workspace, quick=True)
        assert home["studies"][0]["title"] == "Trial"
        assert home["check_latest"] is enabled


def test_nmr_example_has_local_data_and_actionable_phase_hint(workspace, monkeypatch, capsys):
    from scpy_installer import studies
    from scpy_installer.notebook_analysis import analyze

    monkeypatch.setattr(studies, "inspect_extensions", lambda *a, **k: {"packages": [], "plugins": []})
    monkeypatch.setattr(sys, "argv", ["desktop_backend", "create", str(workspace),
                                     "--title", "Example 1D NMR study", "--nmr-demo"])
    assert desktop_backend.main() == 0
    folder = workspace / "workspace/studies" / json.loads(capsys.readouterr().out)["result"]["study"]
    meta = json.loads((folder / "study.json").read_text())
    notebook = json.loads((folder / meta["notebook"]).read_text())
    acquisition = folder / "data/phase.fid"
    assert (acquisition / "fid").stat().st_size == 32 + 28 + 1024 * 8
    assert (acquisition / "procpar").is_file()
    code = []
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            assert cell["execution_count"] is None and not cell["outputs"]
            code.append("".join(cell["source"]))
            compile(code[-1], "<example>", "exec")
    assert "phase_label" in str(analyze(code)["operations"][-1]["details"])
    code[-1] = code[-1].replace('"5°"', '"15°"')
    assert "phase_label" not in str(analyze(code))
