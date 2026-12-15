"""Restart ordering must protect workspaces and never mutate before shutdown."""

import io
import json

import pytest

from scpy_installer import core
from scpy_installer import restart


def test_closed_jupyter_stays_closed_after_change(tmp_path, monkeypatch):
    monkeypatch.setattr(restart, "launch", lambda *args, **kwargs: pytest.fail("Closed workspace must stay closed"))
    assert restart.apply_change(tmp_path, lambda: "done") == "done"


def test_change_runs_after_shutdown_and_restarts_same_port(tmp_path, monkeypatch):
    calls = []
    servers = [{"port": 8893}]
    monkeypatch.setattr(restart, "save_before_restart", lambda *args, **kwargs: None)
    monkeypatch.setattr(restart, "stop_servers", lambda *args, **kwargs: calls.append("stop"))

    def launch(root, **kwargs):
        calls.append(("launch", kwargs["port"]))
        return object()

    monkeypatch.setattr(restart, "launch", launch)
    monkeypatch.setattr(restart, "wait_for_jupyter", lambda *args: calls.append("ready"))
    result = restart.apply_change(tmp_path, lambda: calls.append("change") or "done", servers, emit=lambda text: None, save_mode="save")
    assert result == "done"
    assert calls == ["stop", "change", ("launch", 8893), "ready"]


def test_failed_change_still_restarts_previously_running_jupyter(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(restart, "save_before_restart", lambda *args, **kwargs: None)
    monkeypatch.setattr(restart, "stop_servers", lambda *args, **kwargs: None)
    monkeypatch.setattr(restart, "launch", lambda *args, **kwargs: calls.append("launch"))
    monkeypatch.setattr(restart, "wait_for_jupyter", lambda *args: calls.append("ready"))

    def fail():
        raise ValueError("dependency conflict")

    with pytest.raises(ValueError, match="dependency conflict"):
        restart.apply_change(tmp_path, fail, [{"port": 8893}], emit=lambda text: None, save_mode="save")
    assert calls == ["launch", "ready"]


def test_incomplete_shutdown_prevents_package_changes(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise TimeoutError("still shutting down")

    monkeypatch.setattr(restart, "save_before_restart", lambda *args, **kwargs: None)
    monkeypatch.setattr(restart, "stop_servers", fail)
    with pytest.raises(TimeoutError):
        restart.apply_change(tmp_path, lambda: pytest.fail("Must not change packages"), [{"port": 8893}], save_mode="save")


def test_server_detection_ignores_other_roots_and_nonlocal_hosts(tmp_path, monkeypatch):
    (tmp_path / core.MARKER).write_text(json.dumps({"kind": core.KIND, "id": "a" * 32, "root": str(tmp_path), "status": "ready"}))
    runtime = tmp_path / "config/runtime"
    runtime.mkdir(parents=True)
    base = {"root_dir": str(tmp_path / "workspace"), "hostname": "127.0.0.1", "port": 8893, "token": "test-only-token"}
    for number, overrides in enumerate([{}, {"root_dir": str(tmp_path / "other")}, {"hostname": "external.example"}]):
        (runtime / f"jpserver-{number}.json").write_text(json.dumps({**base, **overrides}))
    requests = []
    monkeypatch.setattr(restart, "_request", lambda server, path: requests.append(server) or 200)
    servers = restart.running_servers(tmp_path)
    assert len(servers) == 1
    assert len(requests) == 1
    assert servers[0]["port"] == 8893


def test_unconfirmed_save_prevents_shutdown_and_package_changes(tmp_path, monkeypatch):
    def refuse(*args, **kwargs):
        raise RuntimeError("Save not confirmed")

    monkeypatch.setattr(restart, "save_before_restart", refuse)
    monkeypatch.setattr(restart, "stop_servers", lambda *args, **kwargs: pytest.fail("Must not stop JupyterLab"))
    with pytest.raises(RuntimeError, match="Save not confirmed"):
        restart.apply_change(tmp_path, lambda: pytest.fail("Must not change packages"), [{"port": 8893}], save_mode="save")


def test_all_servers_confirm_saving_before_any_commit(monkeypatch):
    calls = []
    monkeypatch.setattr(restart.urllib.request, "urlopen", lambda *args, **kwargs: io.BytesIO(b"[]"))

    def bridge(server, action, body=None):
        calls.append((server["port"], action))
        return {"saved": True, "ticket": "test-ticket", "protocol": 7, "browser_detach": True, "guarded_stop": True, "dirty_only": True, "protect_study_data": True}

    monkeypatch.setattr(restart, "_bridge_request", bridge)
    restart.save_before_restart([{"port": 8915, "token": "test"}, {"port": 8916, "token": "test"}], emit=lambda text: None)
    assert calls == [(8915, "capabilities"), (8915, "save"), (8916, "capabilities"), (8916, "save"), (8915, "commit"), (8916, "commit")]


def test_busy_kernel_prevents_save_and_cancels_pending_jobs(monkeypatch):
    calls = []
    monkeypatch.setattr(restart.urllib.request, "urlopen", lambda *args, **kwargs: io.BytesIO(b'[{"execution_state":"busy"}]'))
    monkeypatch.setattr(restart, "_bridge_request", lambda server, action: calls.append(action) or {"protocol": 7, "browser_detach": True, "guarded_stop": True, "dirty_only": True, "protect_study_data": True})
    with pytest.raises(RuntimeError, match="still executing"):
        restart.save_before_restart([{"port": 8915, "token": "test"}])
    assert calls == ["capabilities", "cancel"]


def test_old_bridge_is_refused_before_any_document_save(monkeypatch):
    calls = []
    monkeypatch.setattr(restart, "_bridge_request", lambda server, action: calls.append(action) or {})
    with pytest.raises(RuntimeError, match="protect linked study data"):
        restart.save_before_restart([{"port": 8915, "token": "test"}])
    assert calls == ["capabilities", "cancel"]


def test_manual_confirmation_prepares_tabs_without_saving(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(restart, "save_before_restart", lambda *args, **kwargs: calls.append(("prepare", kwargs["save"])))
    monkeypatch.setattr(restart, "_bridge_request", lambda *args, **kwargs: pytest.fail("No bridge needed in manual mode"))
    monkeypatch.setattr(restart, "stop_servers", lambda *args, **kwargs: calls.append("stop"))
    monkeypatch.setattr(restart, "launch", lambda *args, **kwargs: calls.append("launch"))
    monkeypatch.setattr(restart, "wait_for_jupyter", lambda *args: calls.append("ready"))
    restart.apply_change(tmp_path, lambda: calls.append("change"), [{"port": 8915}], save_mode="manual", emit=lambda text: None)
    assert calls == [("prepare", False), "stop", "change", "launch", "ready"]


def test_manual_shutdown_failure_cancels_prepared_tabs_without_changing_packages(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise TimeoutError("still running")

    monkeypatch.setattr(restart, "stop_servers", fail)
    monkeypatch.setattr(restart, "save_before_restart", lambda *args, **kwargs: {})
    monkeypatch.setattr(restart, "_bridge_request", lambda server, action: None if action == "cancel" else pytest.fail("Only cancellation expected"))
    with pytest.raises(TimeoutError):
        restart.apply_change(tmp_path, lambda: pytest.fail("Must not change"), [{"port": 8915}], save_mode="manual")


@pytest.mark.parametrize("mode", [None, "cancel", "unexpected"])
def test_restart_requires_explicit_save_policy(tmp_path, monkeypatch, mode):
    monkeypatch.setattr(restart, "stop_servers", lambda *args, **kwargs: pytest.fail("Must not stop"))
    monkeypatch.setattr(restart, "save_before_restart", lambda *args, **kwargs: pytest.fail("Must not save"))
    with pytest.raises(ValueError, match="Choose whether"):
        restart.apply_change(tmp_path, lambda: pytest.fail("Must not change"), [{"port": 8915}], save_mode=mode)


def test_parked_browser_tabs_reuse_every_original_server_without_new_browser(tmp_path, monkeypatch):
    calls = []
    servers = [{'port':8915}, {'port':8916}]
    monkeypatch.setattr(restart, 'save_before_restart', lambda *args, **kwargs: {8915:{'clients':2,'ticket':'one'}, 8916:{'clients':1,'ticket':'two'}})
    monkeypatch.setattr(restart, 'stop_servers', lambda *args, **kwargs: calls.append('stopped'))
    monkeypatch.setattr(restart, 'launch', lambda root, **kwargs: calls.append(kwargs))
    monkeypatch.setattr(restart, 'wait_for_jupyter', lambda *args: None)
    restart.apply_change(tmp_path, lambda: calls.append('changed'), servers, save_mode='save', emit=lambda text:None)
    assert calls == ['stopped', 'changed', {'no_browser':True, 'port':8915}, {'no_browser':True, 'port':8916}]


def test_maintenance_restart_keeps_desktop_launch_mode(tmp_path, monkeypatch):
    launches = []
    monkeypatch.setattr(restart, "save_before_restart", lambda *a, **k: {8915: {"clients": 1, "ticket": "verified", "desktop": True}})
    monkeypatch.setattr(restart, "stop_servers", lambda *a, **k: None)
    monkeypatch.setattr(restart, "launch", lambda root, **kwargs: launches.append(kwargs))
    monkeypatch.setattr(restart, "wait_for_jupyter", lambda *a: None)
    restart.apply_change(tmp_path, lambda: None, [{"port": 8915}], save_mode="save", emit=lambda line: None)
    assert launches == [{"no_browser": True, "port": 8915, "desktop": True}]



@pytest.mark.parametrize("reported,explicit", [(True, False), (False, True)])
def test_desktop_manager_preserves_mode_with_older_bridge(tmp_path, monkeypatch, reported, explicit):
    launches = []
    monkeypatch.setattr(restart, "save_before_restart", lambda *a, **k: {8915: {"clients": 1, "ticket": "verified", **({"desktop": True} if reported else {})}})
    monkeypatch.setattr(restart, "stop_servers", lambda *a, **k: None)
    monkeypatch.setattr(restart, "launch", lambda root, **kwargs: launches.append(kwargs))
    monkeypatch.setattr(restart, "wait_for_jupyter", lambda *a: None)
    restart.apply_change(tmp_path, lambda: None, [{"port": 8915}], save_mode="save", desktop=explicit, emit=lambda line: None)
    assert launches == [{"no_browser": True, "port": 8915, "desktop": True}]

def test_guarded_stop_rejects_late_client_and_recovers_already_stopped_server(tmp_path, monkeypatch):
    first = {'port':8915, 'runtime':str(tmp_path/'first.json')}
    second = {'port':8916, 'runtime':str(tmp_path/'second.json')}
    servers = [first, second]
    tickets = {8915:{'clients':1,'ticket':'first'},8916:{'clients':1,'ticket':'second'}}
    monkeypatch.setattr(restart, 'running_servers', lambda root:servers)
    monkeypatch.setattr(restart, 'save_before_restart', lambda *args, **kwargs:tickets)
    calls = []
    def bridge(server, action, body=None):
        calls.append((server['port'],action))
        if action == 'stop':
            assert body['ticket'] == tickets[server['port']]['ticket']
            if server['port'] == 8916:raise RuntimeError('Browser state changed')
            return {'stopping':True}
        return {}
    monkeypatch.setattr(restart, '_bridge_request', bridge)
    monkeypatch.setattr(restart, '_request', lambda *args, **kwargs:pytest.fail('Managed stop must not use the unguarded shutdown API'))
    monkeypatch.setattr(restart, 'launch', lambda root, **kwargs:calls.append(('launch',kwargs['port'])))
    monkeypatch.setattr(restart, 'wait_for_jupyter', lambda *args:None)
    monkeypatch.setattr(restart, "wait_for_workspace_python", lambda root: pytest.fail("Another server is still active"))
    with pytest.raises(restart.StopFailure,match='Browser state changed'):
        restart.apply_change(tmp_path,lambda:pytest.fail('No package change after invalidated shutdown'),servers,save_mode='save',emit=lambda text:None)
    assert calls == [(8915,'stop'),(8916,'stop'),(8915,'cancel'),(8916,'cancel'),('launch',8915)]


def test_password_server_is_detected_for_connection_details_and_blocks_unauthenticated_config_change(tmp_path,monkeypatch):
    (tmp_path/core.MARKER).write_text(json.dumps({'kind':core.KIND,'id':'a'*32,'root':str(tmp_path),'status':'ready'}))
    runtime=tmp_path/'config/runtime';runtime.mkdir(parents=True)
    (runtime/'jpserver-1.json').write_text(json.dumps({'root_dir':str(tmp_path/'workspace'),'hostname':'127.0.0.1','port':8890,'token':'','password':True}))
    requests=[]
    def public_version(url,**kwargs):
        requests.append(url)
        return io.BytesIO(b'{"version":"2.21.1"}')
    monkeypatch.setattr(restart.urllib.request,'urlopen',public_version)
    servers=restart.running_servers(tmp_path)
    assert len(servers)==1 and servers[0]['password']
    assert requests == ['http://127.0.0.1:8890/api']
    monkeypatch.setattr(restart,'_bridge_request',lambda server,action,body=None: {} if action=='cancel' else pytest.fail('Do not try to bypass password authentication'))
    with pytest.raises(RuntimeError,match='password authentication'):
        restart.save_before_restart(servers)


def test_software_failure_survives_successful_restart(tmp_path, monkeypatch):
    from scpy_installer.recovery_fs import FilesystemError

    events = []
    error = FilesystemError("copy a software file", OSError("private file name"), (tmp_path,))
    monkeypatch.setattr(restart, "save_before_restart", lambda *args, **kwargs: {})
    monkeypatch.setattr(restart, "stop_servers", lambda *args, **kwargs: None)
    monkeypatch.setattr(restart, "launch", lambda *args, **kwargs: events.append("launch"))
    monkeypatch.setattr(restart, "wait_for_jupyter", lambda *args: events.append("ready"))

    def fail():
        raise error

    with pytest.raises(FilesystemError) as caught:
        restart.apply_change(tmp_path, fail, [{"port": 8915}], save_mode="save")
    assert caught.value is error
    assert events == ["launch", "ready"]


def test_failed_reopen_does_not_replace_primary_stop_error(tmp_path, monkeypatch):
    server = {"port": 8890, "runtime": str(tmp_path / "missing.json")}
    primary = restart.StopFailure("primary stop error", [server])

    def fail_stop(*args, **kwargs):
        raise primary

    def fail_reopen(*args, **kwargs):
        raise TimeoutError("secondary process check")

    monkeypatch.setattr(restart, "save_before_restart", lambda *args, **kwargs: {})
    monkeypatch.setattr(restart, "stop_servers", fail_stop)
    monkeypatch.setattr(restart, "_bridge_request", lambda *args: None)
    monkeypatch.setattr(restart, "launch", fail_reopen)
    with pytest.raises(restart.StopFailure) as caught:
        restart.apply_change(tmp_path, lambda: pytest.fail("Must not mutate"), [server], save_mode="save")
    assert caught.value is primary
    assert isinstance(primary.recovery_errors[0], TimeoutError)


@pytest.mark.parametrize("progress_error", [BrokenPipeError, KeyboardInterrupt])
def test_restart_progress_failure_does_not_hide_primary_operation_error(tmp_path, monkeypatch, progress_error):
    primary = RuntimeError("scientific update failed")
    reopened = []
    server = {"port": 8890}

    def operation():
        raise primary

    def emit(message):
        if message.startswith(("Starting JupyterLab", "JupyterLab has restarted")):
            raise progress_error

    monkeypatch.setattr(restart, "save_before_restart", lambda *args, **kwargs: {})
    monkeypatch.setattr(restart, "stop_servers", lambda *args, **kwargs: None)
    monkeypatch.setattr(restart, "launch", lambda *args, **kwargs: reopened.append(kwargs["port"]))
    monkeypatch.setattr(restart, "wait_for_jupyter", lambda *args: None)
    with pytest.raises(RuntimeError) as caught:
        restart.apply_change(tmp_path, operation, [server], save_mode="save", emit=emit)
    assert caught.value is primary
    assert reopened == [8890]
