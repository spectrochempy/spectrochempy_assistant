"""A save acknowledgement is required from every connected Lab instance."""

import asyncio
import importlib.util
import zipfile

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
        if not self.reply:
            return
        if message["type"] == "prepare":
            response = {"type": "plan", "documents": self.documents}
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


def test_save_deduplicates_clean_copy_and_preserves_dirty_owner():
    async def scenario():
        coordinator = backend.SaveCoordinator()
        dirty = Browser(coordinator, [document()])
        clean = Browser(coordinator, [document(dirty=False)])
        result = await coordinator.save()
        assert result["saved"] and result["clients"] == 2 and result["documents"] == 1
        assert next(m for m in dirty.messages if m["type"] == "save")["paths"] == ["test.ipynb"]
        assert next(m for m in clean.messages if m["type"] == "save")["paths"] == []
        coordinator.commit(result["ticket"])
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
            coordinator.commit(result["ticket"])
        coordinator.cancel()
    asyncio.run(scenario())


def test_bundled_wheel_contains_both_extensions_and_enablement(tmp_path):
    wheel = make_wheel(tmp_path)
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        assert "scpy_installer_save_bridge/__init__.py" in names
        assert any("labextensions/scpy-installer-save-bridge/static/remoteEntry" in n for n in names)
        assert any("jupyter_server_config.d/scpy-installer-save-bridge.json" in n for n in names)
        assert any(bridge_version() in n and n.endswith("/RECORD") for n in names)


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
