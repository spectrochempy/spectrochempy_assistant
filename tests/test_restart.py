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
        return {"saved": True, "ticket": "test-ticket", "protocol": 4, "browser_detach": True, "dirty_only": True, "protect_study_data": True}

    monkeypatch.setattr(restart, "_bridge_request", bridge)
    restart.save_before_restart([{"port": 8915, "token": "test"}, {"port": 8916, "token": "test"}], emit=lambda text: None)
    assert calls == [(8915, "capabilities"), (8915, "save"), (8916, "capabilities"), (8916, "save"), (8915, "commit"), (8916, "commit")]


def test_busy_kernel_prevents_save_and_cancels_pending_jobs(monkeypatch):
    calls = []
    monkeypatch.setattr(restart.urllib.request, "urlopen", lambda *args, **kwargs: io.BytesIO(b'[{"execution_state":"busy"}]'))
    monkeypatch.setattr(restart, "_bridge_request", lambda server, action: calls.append(action) or {"protocol": 4, "browser_detach": True, "dirty_only": True, "protect_study_data": True})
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
    monkeypatch.setattr(restart, 'save_before_restart', lambda *args, **kwargs: {8915:2, 8916:1})
    monkeypatch.setattr(restart, 'stop_servers', lambda *args, **kwargs: calls.append('stopped'))
    monkeypatch.setattr(restart, 'launch', lambda root, **kwargs: calls.append(kwargs))
    monkeypatch.setattr(restart, 'wait_for_jupyter', lambda *args: None)
    restart.apply_change(tmp_path, lambda: calls.append('changed'), servers, save_mode='save', emit=lambda text:None)
    assert calls == ['stopped', 'changed', {'no_browser':True, 'port':8915}, {'no_browser':True, 'port':8916}]
