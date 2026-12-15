"""A save acknowledgement is required from every connected Lab instance."""

import asyncio
import importlib.util
import zipfile
from pathlib import Path

import pytest

from scpy_installer.save_bridge import ASSETS
from scpy_installer.save_bridge import bridge_version
from scpy_installer.save_bridge import make_wheel

spec = importlib.util.spec_from_file_location("bridge_backend", ASSETS / "__init__.py")
backend = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backend)


class Browser:
    def __init__(self, coordinator, documents=(), error=False, reply=True):
        self.coordinator = coordinator
        self.documents = list(documents)
        self.messages = []
        self.error = error
        self.reply = reply
        coordinator.join(self)

    def write_message(self, message):
        self.messages.append(message)
        if message['type'] == 'hello':
            self.coordinator.receive(self, {'type':'hello', 'protocol':7})
            return
        if not self.reply:
            return
        if message["type"] == "prepare":
            response = {"type": "plan", "documents": self.documents}
        elif message["type"] == "detach":
            asyncio.get_running_loop().call_soon(self.coordinator.leave, self)
            asyncio.get_running_loop().call_soon(self.coordinator.park, message["id"], message["browser"])
            return
        elif message["type"] == "save":
            response = {"type": "error", "message": "Disk full"} if self.error else {"type": "saved"}
        else:
            return
        asyncio.get_running_loop().call_soon(self.coordinator.receive, self, {**response, "id": message["id"]})


def document(dirty=True, writable=True):
    return {"path": "test.ipynb", "dirty": dirty, "writable": writable}


def test_no_browser_refuses_to_guess_saved_state():
    async def scenario():
        with pytest.raises(RuntimeError, match="No JupyterLab browser"):
            await backend.SaveCoordinator().save()
    asyncio.run(scenario())


def test_cached_old_frontend_is_rejected_before_any_document_save():
    async def scenario():
        coordinator = backend.SaveCoordinator()
        browser = Browser(coordinator, [document()])
        coordinator.protocols[browser] = 0
        with pytest.raises(RuntimeError, match='older Assistant extension'):
            await coordinator.save()
        assert not any(m['type'] == 'prepare' for m in browser.messages)
        assert coordinator.job is None
    asyncio.run(scenario())


def test_save_deduplicates_clean_copy_and_preserves_dirty_owner():
    async def scenario():
        coordinator = backend.SaveCoordinator()
        dirty = Browser(coordinator, [document()])
        clean = Browser(coordinator, [document(dirty=False)])
        result = await coordinator.save()
        assert result["saved"] and result["clients"] == 2 and result["documents"] == 1
        assert next(m for m in dirty.messages if m["type"] == "save")["paths"] == ["test.ipynb"]
        assert next(m for m in clean.messages if m["type"] == "save")["paths"] == []
        await coordinator.commit(result["ticket"])
        assert coordinator.job["phase"] == "committed"
        coordinator.cancel()
    asyncio.run(scenario())


@pytest.mark.parametrize("case,reason", [("duplicate", "multiple browser"), ("readonly", "read-only"), ("failure", "Disk full"), ("timeout", "^$")])
def test_unconfirmed_save_unfreezes_and_refuses(case, reason):
    async def scenario():
        coordinator = backend.SaveCoordinator()
        browser = Browser(coordinator, [document(writable=case != "readonly")], error=case == "failure", reply=case != "timeout")
        if case == "duplicate":
            Browser(coordinator, [document()])
        with pytest.raises((RuntimeError, TimeoutError), match=reason):
            await coordinator.save(timeout=.02)
        assert coordinator.job is None
        assert browser.messages[-1]["type"] == "cancel"
    asyncio.run(scenario())


@pytest.mark.parametrize("change", ["disconnect", "dirty", "connect"])
def test_state_change_after_saving_invalidates_ticket(change):
    async def scenario():
        coordinator = backend.SaveCoordinator()
        browser = Browser(coordinator)
        result = await coordinator.save()
        if change == "disconnect":
            coordinator.leave(browser)
        elif change == "dirty":
            coordinator.receive(browser, {"type": "error", "id": result["ticket"], "message": "Changed after saving"})
        else:
            Browser(coordinator)
        with pytest.raises(RuntimeError, match="state changed"):
            await coordinator.commit(result["ticket"])
        coordinator.cancel()
    asyncio.run(scenario())


def test_bundled_wheel_contains_both_extensions_and_enablement(tmp_path):
    wheel = make_wheel(tmp_path)
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        assert "scpy_installer_save_bridge/__init__.py" in names
        assert "scpy_installer_save_bridge/gallery_catalog.py" in names
        assert "scpy_installer_save_bridge/https.py" in names
        assert "scpy_installer_save_bridge/restart.html" in names
        assert any("labextensions/scpy-installer-save-bridge/static/remoteEntry" in n for n in names)
        assert any("jupyter_server_config.d/scpy-installer-save-bridge.json" in n for n in names)
        assert any(bridge_version() in n and n.endswith("/RECORD") for n in names)


def test_bundled_wheel_accepts_relative_output_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    wheel = make_wheel(Path("."))
    assert not wheel.is_absolute()
    assert wheel.is_file()
    assert zipfile.is_zipfile(wheel)


def test_clean_documents_are_not_rewritten_during_restart():
    async def scenario():
        coordinator = backend.SaveCoordinator()
        browser = Browser(coordinator, [{"path": "studies/demo/data/raw.csv", "dirty": False, "writable": True}])
        await coordinator.save()
        assert next(m for m in browser.messages if m["type"] == "save")["paths"] == []
        coordinator.cancel()
    asyncio.run(scenario())


def test_dirty_original_measurement_requires_manual_decision_before_restart():
    async def scenario():
        coordinator = backend.SaveCoordinator()
        browser = Browser(coordinator, [{"path": "studies/demo/data/raw.csv", "dirty": True, "writable": True}])
        with pytest.raises(RuntimeError, match="raw study data"):
            await coordinator.save()
        assert not any(m["type"] == "save" for m in browser.messages)
        assert browser.messages[-1]["type"] == "cancel"
    asyncio.run(scenario())


def test_restart_requires_neutral_page_receipt_and_old_socket_disconnect():
    async def scenario():
        coordinator = backend.SaveCoordinator()
        browser = Browser(coordinator)
        result = await coordinator.save()
        browser.reply = False
        task = asyncio.create_task(coordinator.commit(result['ticket'], timeout=.2))
        await asyncio.sleep(0)
        receipt = browser.messages[-1]
        with pytest.raises(RuntimeError, match='Unknown browser'):
            coordinator.park(result['ticket'], 'wrong-browser')
        coordinator.park(result['ticket'], receipt['browser'])
        await asyncio.sleep(0)
        assert not task.done(), 'The old Lab page is still connected'
        coordinator.leave(browser)
        await task
        assert coordinator.job['phase'] == 'committed'
    asyncio.run(scenario())


def test_missing_detachment_receipt_aborts_restart_and_unfreezes():
    async def scenario():
        coordinator = backend.SaveCoordinator()
        browser = Browser(coordinator)
        result = await coordinator.save()
        browser.reply = False
        with pytest.raises(TimeoutError):
            await coordinator.commit(result['ticket'], timeout=.02)
        assert coordinator.job is None
        assert browser.messages[-1]['type'] == 'cancel'
    asyncio.run(scenario())


def test_all_browser_tabs_must_park_before_commit_returns():
    async def scenario():
        coordinator = backend.SaveCoordinator()
        first = Browser(coordinator)
        second = Browser(coordinator)
        result = await coordinator.save()
        second.reply = False
        task = asyncio.create_task(coordinator.commit(result['ticket'], timeout=.2))
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert not task.done()
        receipt = second.messages[-1]
        coordinator.leave(second)
        coordinator.park(result['ticket'], receipt['browser'])
        await task
        assert first not in coordinator.clients and second not in coordinator.clients
    asyncio.run(scenario())


def test_manual_preparation_never_saves_a_dirty_document():
    async def scenario():
        coordinator = backend.SaveCoordinator()
        browser = Browser(coordinator, [document()])
        with pytest.raises(RuntimeError, match='unsaved changes'):
            await coordinator.save(save=False)
        assert not any(m['type'] == 'save' for m in browser.messages)
        assert coordinator.job is None
    asyncio.run(scenario())


def test_manual_preparation_without_browser_is_safe_and_does_not_guess_a_save():
    async def scenario():
        coordinator = backend.SaveCoordinator()
        result = await coordinator.save(save=False)
        assert result['clients'] == 0
        await coordinator.commit(result['ticket'])
        assert coordinator.job['phase'] == 'committed'
    asyncio.run(scenario())


def test_restart_recovery_survives_new_server_and_is_scoped_to_user(tmp_path):
    store = backend.RestartStore(tmp_path/'recovery')
    record = {'owner':'scientist', 'url':'/lab/workspaces/test', 'inputs':{'chat-a':{'value':'Unsent draft', 'attachments':[], 'mentions':[]}}}
    key = store.save(record)
    fresh_server = backend.RestartStore(tmp_path/'recovery')
    assert fresh_server.load(key, 'scientist') == record
    with pytest.raises(RuntimeError, match='different Jupyter user'):
        fresh_server.load(key, 'someone-else')
    import os
    if os.name == 'posix':
        assert store.path(key).stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize('key', ['../outside','x'*31,'/'*32])
def test_restart_receipt_paths_cannot_escape_runtime(tmp_path, key):
    with pytest.raises(RuntimeError, match='Invalid restart receipt'):
        backend.RestartStore(tmp_path).load(key, 'scientist')


def test_restart_checkpoint_requires_active_ticket_and_local_lab_url(tmp_path):
    coordinator = backend.SaveCoordinator(backend.RestartStore(tmp_path))
    with pytest.raises(RuntimeError, match='cancelled'):
        coordinator.checkpoint('bad','bad',{},'scientist','')
    coordinator.job = {'phase':'detaching','id':'ticket'}
    coordinator.browser_ids['client'] = 'browser'
    with pytest.raises(RuntimeError, match='inside this JupyterLab'):
        coordinator.checkpoint('ticket','browser',{'url':'https://example.com/lab','inputs':{}},'scientist','')
    key = coordinator.checkpoint('ticket','browser',{'url':'/lab/workspaces/one','inputs':{}},'scientist','')
    assert coordinator.store.load(key, 'scientist')['ticket'] == 'ticket'


def test_late_browser_after_commit_invalidates_guarded_shutdown():
    async def scenario():
        coordinator = backend.SaveCoordinator()
        Browser(coordinator)
        result = await coordinator.save()
        await coordinator.commit(result['ticket'])
        assert coordinator.job['phase'] == 'committed'
        late = Browser(coordinator)
        assert late in coordinator.clients
        assert coordinator.job is None
        stopped = []
        with pytest.raises(RuntimeError, match='state changed'):
            coordinator.stop(result['ticket'], lambda: stopped.append(True))
        assert not stopped
    asyncio.run(scenario())


def test_guarded_shutdown_stops_accepting_connections_without_an_await_gap():
    async def scenario():
        coordinator = backend.SaveCoordinator()
        Browser(coordinator)
        result = await coordinator.save()
        await coordinator.commit(result['ticket'])
        states = []
        coordinator.stop(result['ticket'], lambda: states.append((coordinator.job['phase'], set(coordinator.clients))))
        assert states == [('stopping', set())]
    asyncio.run(scenario())


def test_server_processing_guard_covers_unmounted_or_closed_chat_at_every_boundary():
    from types import SimpleNamespace
    async def scenario():
        persona=SimpleNamespace(processing=True)
        settings={'jupyter-ai':{'persona-managers':{'hidden-chat':SimpleNamespace(personas={'agent':persona})}}}
        coordinator=backend.SaveCoordinator(ensure_idle=lambda:backend.ensure_ai_idle(settings))
        with pytest.raises(RuntimeError,match='still running'):
            await coordinator.save(save=False)
        assert coordinator.job is None
        persona.processing=False
        prepared=await coordinator.save(save=False)
        persona.processing=True
        with pytest.raises(RuntimeError,match='still running'):
            await coordinator.commit(prepared['ticket'])
        persona.processing=False
        await coordinator.commit(prepared['ticket'])
        persona.processing=True
        stopped=[]
        with pytest.raises(RuntimeError,match='still running'):
            coordinator.stop(prepared['ticket'],lambda:stopped.append(True))
        assert not stopped
        persona.processing=False
        coordinator.stop(prepared['ticket'],lambda:stopped.append(True))
        assert stopped==[True]
    asyncio.run(scenario())


def test_partial_recovery_consumption_survives_reload_without_resurrecting_drafts(tmp_path):
    store = backend.RestartStore(tmp_path)
    key = store.save({'owner':'scientist', 'inputs':{'A':{'value':'sent later'}, 'B':{'value':'unopened'}}})
    with pytest.raises(RuntimeError, match='different Jupyter user'):
        store.consume(key, 'other', ['A'])
    assert store.consume(key, 'scientist', ['A']) == 1
    fresh = backend.RestartStore(tmp_path)
    assert fresh.load(key, 'scientist')['inputs'] == {'B':{'value':'unopened'}}
    assert fresh.consume(key, 'scientist', ['A']) == 1
    assert fresh.consume(key, 'scientist', ['B']) == 0
    assert fresh.load(key, 'scientist')['inputs'] == {}
    assert fresh.load(key, 'scientist')['consumed'] is True
    assert fresh.consume(key, 'scientist', ['B']) == 0
    with pytest.raises(RuntimeError, match='different Jupyter user'):
        fresh.consume(key, 'other', [])


def test_next_handover_keeps_predecessor_until_recovery_then_retires_it(tmp_path):
    store = backend.RestartStore(tmp_path)
    previous = store.save({'owner':'scientist', 'inputs':{'B':{'value':'pending'}}})
    coordinator = backend.SaveCoordinator(store)
    coordinator.job = {'phase':'detaching', 'id':'ticket'}
    coordinator.browser_ids['client'] = 'browser'
    current = coordinator.checkpoint('ticket', 'browser', {'url':'/lab', 'inputs':{'B':{'value':'pending'}, 'A':{'value':'new'}}}, 'scientist', '', previous)
    assert store.path(previous).exists()  # A failed navigation must remain recoverable.
    assert store.load(current, 'scientist')['inputs']['B']['value'] == 'pending'
    with pytest.raises(RuntimeError, match='different Jupyter user'):
        store.consume(current, 'other', [])
    assert store.path(previous).exists()
    assert store.consume(current, 'scientist', []) == 2
    assert not store.path(previous).exists()
    assert store.consume(current, 'scientist', ['A']) == 1
    assert store.load(current, 'scientist')['inputs'] == {'B':{'value':'pending'}}
    store.consume(current, 'scientist', ['B'])
    assert list(tmp_path.iterdir()) == [store.path(current)]
    assert store.load(current, 'scientist')['inputs'] == {}


def test_desktop_discard_only_exempts_the_confirming_page_on_explicit_quit():
    async def scenario():
        coordinator = backend.SaveCoordinator()
        owner = Browser(coordinator, [{**document(), "discard": True}])
        other = Browser(coordinator, [document()])
        with pytest.raises(RuntimeError, match="unsaved changes"):
            await coordinator.save(save=False, discard_token="one-request")
        other.documents = [document(dirty=False)]
        with pytest.raises(RuntimeError, match="unsaved changes"):
            await coordinator.save(save=False)
        await coordinator.save(save=False, discard_token="one-request")
        assert [msg["paths"] for msg in owner.messages if msg["type"] == "save"] == [[]]
        assert [msg["paths"] for msg in other.messages if msg["type"] == "save"] == [[]]
        coordinator.cancel()
        await coordinator.save()
        assert [msg["paths"] for msg in owner.messages if msg["type"] == "save"][-1] == ["test.ipynb"]
        coordinator.cancel()
    asyncio.run(scenario())
