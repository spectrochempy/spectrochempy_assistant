"""Authenticated browser save acknowledgements for the local installer."""

import asyncio
import json
import secrets
import os
from pathlib import Path
from urllib.parse import urlsplit

from jupyter_core.utils import ensure_async
from jupyter_server.auth.decorator import authorized
from jupyter_server.auth.decorator import ws_authenticated
from jupyter_server.base.handlers import APIHandler
from jupyter_server.base.handlers import JupyterHandler
from jupyter_server.base.websocket import WebSocketMixin
from jupyter_server.utils import url_path_join
from tornado import web
from tornado.websocket import WebSocketHandler


class RestartStore:
    """Private, authenticated recovery of unsent inputs across server restarts."""
    def __init__(self, directory):
        self.directory = Path(directory)

    def path(self, key):
        if not isinstance(key, str) or len(key) != 32 or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in key):
            raise RuntimeError("Invalid restart receipt")
        if self.directory.is_symlink():
            raise RuntimeError("The restart recovery folder must not be a symbolic link")
        path = self.directory / (key + ".json")
        if path.is_symlink():
            raise RuntimeError("Invalid restart recovery file")
        return path

    def save(self, record):
        content = json.dumps(record, ensure_ascii=False).encode("utf-8")
        if len(content) > 10 * 1024 * 1024:
            raise RuntimeError("Unsent chat attachments are too large to preserve for restart; send or remove them first")
        key = secrets.token_urlsafe(24)
        path = self.path(key)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
        return key

    def load(self, key, owner):
        try:
            record = json.loads(self.path(key).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise RuntimeError("Restart receipt unavailable; reopen JupyterLab from the configurator") from None
        if record.get("owner") != owner:
            raise RuntimeError("This restart receipt belongs to a different Jupyter user")
        return record

    def consume(self, key, owner, consumed):
        if not isinstance(consumed, list) or not all(isinstance(item, str) for item in consumed):
            raise RuntimeError("Invalid consumed chat list")
        record = self.recover(key, owner)
        for identity in consumed:
            record["inputs"].pop(identity, None)
        remaining = len(record["inputs"])
        # Retain empty completion metadata so a persisted Desktop pointer or a
        # retried acknowledgement can distinguish consumed inputs from lost data.
        # No consumed draft bodies remain in this record.
        record["consumed"] = not remaining
        temporary = self.save(record)
        try:
            os.replace(self.path(temporary), self.path(key))
        finally:
            self.path(temporary).unlink(missing_ok=True)
        return remaining

    def recover(self, key, owner):
        record = self.load(key, owner)
        previous = record.get("previous")
        if previous and self.path(previous).exists():
            self.load(previous, owner)
            # The new durable receipt now owns the pending inputs. Only retire
            # its predecessor once the new Lab app actually requests recovery.
            self.path(previous).unlink()
        return record


def ensure_ai_idle(settings):
    managers = settings.get("jupyter-ai", {}).get("persona-managers", {})
    if any(persona.processing for manager in managers.values() for persona in manager.personas.values()):
        raise RuntimeError("An AI reply is still running. Wait for it to finish or stop it before restarting.")


class SaveCoordinator:
    def __init__(self, store=None, ensure_idle=lambda: None):
        self.clients = set()
        self.job = None
        self.lease = None
        self.generation = secrets.token_urlsafe(24)
        self.browser_ids = {}
        self.protocols = {}
        self.store = store
        self.ensure_idle = ensure_idle

    def broadcast(self, value):
        for client in tuple(self.clients):
            client.write_message(value)

    def cancel(self, reason="Saving cancelled; JupyterLab was not restarted"):
        if self.lease:
            self.lease.cancel()
            self.lease = None
        job = self.job
        if job:
            job["failure"] = reason
            job["event"].set()
            self.broadcast({"type": "cancel", "id": job["id"], "reason": reason})
            self.job = None

    def join(self, client):
        self.browser_ids[client] = secrets.token_urlsafe(24)
        self.protocols[client] = 0
        if self.job:
            self.cancel("A browser connected during saving; retry when all tabs are ready")
        self.clients.add(client)
        client.write_message({"type": "hello", "protocol": 7})

    def leave(self, client):
        self.clients.discard(client)
        if self.job:
            self.job["event"].set()
        if self.job and self.job["phase"] not in {"detaching", "committed"} and client in self.job["expected"]:
            self.job["failure"] = "A browser disconnected before its saved state could be confirmed"
            self.job["event"].set()

    def receive(self, client, message):
        if message.get("type") == "hello":
            self.protocols[client] = message.get("protocol", 0)
            return
        job = self.job
        if not job or message.get("id") != job["id"] or client not in job["expected"]:
            return
        kind = message.get("type")
        if kind == "error":
            job["failure"] = str(message.get("message", "Browser save failed"))[:500]
        elif kind == "plan" and job["phase"] == "planning":
            documents = message.get("documents")
            if not isinstance(documents, list) or not all(isinstance(d, dict) and isinstance(d.get("path"), str) for d in documents):
                job["failure"] = "Invalid document list from browser"
            else:
                job["plans"][client] = documents
        elif kind == "saved" and job["phase"] == "saving":
            job["saved"].add(client)
        job["event"].set()

    async def wait(self, job, condition, timeout):
        async def ready():
            while not condition():
                if job["failure"]:
                    raise RuntimeError(job["failure"])
                job["event"].clear()
                await job["event"].wait()
            if job["failure"]:
                raise RuntimeError(job["failure"])
        await asyncio.wait_for(ready(), timeout)

    async def save(self, timeout=30, *, save=True, discard_token=None):
        if self.job:
            raise RuntimeError("Another save request is already in progress")
        if not self.clients and save:
            raise RuntimeError("No JupyterLab browser can confirm saving. Open JupyterLab and retry, or save and close it manually.")
        if any(self.protocols.get(client) != 7 for client in self.clients):
            raise RuntimeError("A browser is using an older Assistant extension. Save your documents and reload every JupyterLab browser tab, then retry.")
        self.ensure_idle()
        job = {"id": secrets.token_urlsafe(24), "phase": "planning", "expected": set(self.clients), "plans": {}, "saved": set(), "parked": set(), "failure": None, "event": asyncio.Event()}
        self.job = job
        try:
            self.broadcast({"type": "prepare", "id": job["id"], "save": save,
                            "discard_token": None if save else discard_token})
            await self.wait(job, lambda: len(job["plans"]) == len(job["expected"]), timeout)
            paths = {}
            for client, documents in job["plans"].items():
                for document in documents:
                    if not save and discard_token and document.get("discard") is True:
                        continue
                    path_parts = document["path"].split("/")
                    if document.get("dirty") and len(path_parts) > 3 and path_parts[0] == "studies" and path_parts[2] == "data":
                        raise RuntimeError("A raw study data file has unsaved edits. Save or discard those edits manually before restarting.")
                    if document.get("dirty") and not document.get("writable"):
                        raise RuntimeError("An unsaved document is read-only; save it manually before restarting")
                    if document.get("dirty") and not save:
                        raise RuntimeError("A document still has unsaved changes. Save it or choose Save and continue.")
                    if document.get("writable"):
                        paths.setdefault(document["path"], []).append((client, bool(document.get("dirty"))))
            owners = {client: [] for client in job["expected"]}
            for path, candidates in paths.items():
                dirty = [client for client, changed in candidates if changed]
                if len(dirty) > 1:
                    raise RuntimeError("The same document has unsaved changes in multiple browser tabs; resolve them before restarting")
                if dirty:
                    owners[dirty[0]].append(path)
            job["phase"] = "saving"
            job["event"].clear()
            for client, owned in owners.items():
                client.write_message({"type": "save", "id": job["id"], "paths": owned})
            await self.wait(job, lambda: job["saved"] == job["expected"], timeout)
            job["phase"] = "saved"
            self.lease = asyncio.get_running_loop().call_later(45, self.cancel, "Restart did not proceed; editing is enabled again")
            return {"saved": True, "ticket": job["id"], "clients": len(job["expected"]), "documents": len(paths)}
        except BaseException:
            self.cancel("Saving was not confirmed. No restart was performed.")
            raise

    async def commit(self, ticket, timeout=30):
        job = self.job
        if not job or job["id"] != ticket or job["phase"] != "saved" or job["failure"] or job["expected"] != self.clients:
            raise RuntimeError("The confirmed browser state changed; retry saving before restarting")
        self.ensure_idle()
        if self.lease:
            self.lease.cancel()
            self.lease = None
        job["phase"] = "detaching"
        try:
            for client in job["expected"]:
                client.write_message({"type": "detach", "id": job["id"], "browser": self.browser_ids[client]})
            # Acknowledging a websocket message is not enough: the old Lab page
            # must be unloaded, including its Yjs documents and RTC connections.
            await self.wait(job, lambda: job["parked"] == job["expected"] and not (self.clients & job["expected"]), timeout)
            job["phase"] = "committed"
        except BaseException:
            self.cancel("Browser detachment was not confirmed. No restart was performed.")
            raise

    def park(self, ticket, browser):
        job = self.job
        if not job or job["id"] != ticket or job["phase"] not in {"detaching", "committed"}:
            raise RuntimeError("This restart was cancelled; return to JupyterLab")
        matches = [client for client, identity in self.browser_ids.items() if identity == browser]
        if not matches:
            raise RuntimeError("Unknown browser restart receipt")
        for client in matches:
            if client in job["expected"]:
                job["parked"].add(client)
        job["event"].set()

    def checkpoint(self, ticket, browser, record, owner, base, previous=None):
        job = self.job
        if not self.store or not job or job["phase"] != "detaching" or job["id"] != ticket or browser not in self.browser_ids.values():
            raise RuntimeError("This restart was cancelled; retry from the configurator")
        if not isinstance(record, dict) or set(record) != {"url", "inputs"} or not isinstance(record["url"], str) or not isinstance(record["inputs"], dict):
            raise RuntimeError("Invalid browser recovery record")
        target = urlsplit(record["url"])
        if target.scheme or target.netloc or not (target.path == base + "/lab" or target.path.startswith(base + "/lab/")):
            raise RuntimeError("The restart return location must be inside this JupyterLab")
        if previous:
            self.store.load(previous, owner)
        return self.store.save({**record, "previous": previous, "owner": owner, "generation": self.generation, "ticket": ticket, "browser": browser})

    def stop(self, ticket, stop_server):
        job = self.job
        if not job or job["id"] != ticket or job["phase"] != "committed" or job["failure"] or self.clients:
            raise RuntimeError("The confirmed browser state changed; retry before restarting")
        self.ensure_idle()
        job["phase"] = "stopping"
        stop_server()


class SaveSocket(WebSocketMixin, WebSocketHandler, JupyterHandler):
    @ws_authenticated
    async def get(self):
        if not await ensure_async(self.authorizer.is_authorized(self, self.current_user, "write", "contents")):
            raise web.HTTPError(403)
        await super().get()

    def open(self):
        super().open()
        self.settings["scpy_save_coordinator"].join(self)

    def on_message(self, message):
        try:
            self.settings["scpy_save_coordinator"].receive(self, json.loads(message))
        except (ValueError, TypeError):
            self.close(1003, "Invalid save response")

    def on_close(self):
        self.settings["scpy_save_coordinator"].leave(self)


class SaveHandler(APIHandler):
    @web.authenticated
    @authorized(action="write", resource="contents")
    async def post(self, action):
        coordinator = self.settings["scpy_save_coordinator"]
        try:
            if action == "capabilities":
                result = {"protocol": 7, "dirty_only": True, "protect_study_data": True, "browser_detach": True, "guarded_stop": True, "integrated_chat_retired": os.environ.get("SCPY_MANAGED_CHAT_RETIRED") == "1",
                          "desktop": bool(self.settings.get("page_config_data", {}).get("exposeAppInBrowser", False))}
            elif action == "save":
                result = await coordinator.save()
            elif action == "prepare-manual":
                result = await coordinator.save(save=False, discard_token=(self.get_json_body() or {}).get("discard_token"))
            elif action == "commit":
                await coordinator.commit(self.get_json_body().get("ticket"))
                result = {"committed": True}
            elif action == "park":
                body = self.get_json_body()
                coordinator.park(body.get("ticket"), body.get("browser"))
                result = {"parked": True}
            elif action == "checkpoint":
                body = self.get_json_body()
                key = coordinator.checkpoint(body.get("ticket"), body.get("browser"), body.get("record"), self.current_user.username, self.settings["base_url"].rstrip("/"), body.get("previous"))
                result = {"checkpoint": key}
            elif action == "stop":
                coordinator.stop(self.get_json_body().get("ticket"), self.settings["scpy_stop_server"])
                result = {"stopping": True}
            else:
                coordinator.cancel()
                result = {"cancelled": True}
        except (RuntimeError, TimeoutError) as exc:
            raise web.HTTPError(409, str(exc) or "Browser save confirmation timed out") from exc
        self.finish(result)


class RestartStateHandler(APIHandler):
    @web.authenticated
    @authorized(action="read", resource="contents")
    def get(self):
        coordinator = self.settings["scpy_save_coordinator"]
        self.set_header("Cache-Control", "no-store")
        self.finish({"generation": coordinator.generation, "phase": coordinator.job["phase"] if coordinator.job else "idle"})


class RestartPageHandler(JupyterHandler):
    @web.authenticated
    def get(self):
        nonce = secrets.token_urlsafe(24)
        base = url_path_join(self.settings["base_url"], "scpy-installer-save")
        key = self.get_argument("checkpoint")
        try:
            record = self.settings["scpy_save_coordinator"].store.load(key, self.current_user.username)
        except RuntimeError as exc:
            raise web.HTTPError(409, str(exc)) from exc
        config = {"base": base, "generation": record["generation"], "ticket": record["ticket"], "browser": record["browser"],
                  "url": record["url"], "checkpoint": key}
        self.set_header("Content-Type", "text/html; charset=utf-8")
        self.set_header("Cache-Control", "no-store")
        self.set_header("Content-Security-Policy", f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; connect-src 'self'; base-uri 'none'; frame-ancestors 'self'")
        page = Path(__file__).with_name("restart.html").read_text(encoding="utf-8")
        self.finish(page.replace("__NONCE__", nonce).replace("__CONFIG__", json.dumps(config).replace("<", "\\u003c")))


class RestartCheckpointHandler(APIHandler):
    def record(self, key):
        try:
            return self.settings["scpy_save_coordinator"].store.load(key, self.current_user.username)
        except RuntimeError as exc:
            raise web.HTTPError(409, str(exc)) from exc

    @web.authenticated
    @authorized(action="read", resource="contents")
    def get(self, key):
        self.set_header("Cache-Control", "no-store")
        self.finish({"inputs": self.record(key)["inputs"]})

    @web.authenticated
    @authorized(action="write", resource="contents")
    def post(self, key):
        try:
            remaining = self.settings["scpy_save_coordinator"].store.consume(key, self.current_user.username, self.get_json_body().get("consumed"))
        except RuntimeError as exc:
            raise web.HTTPError(409, str(exc)) from exc
        self.finish({"remaining": remaining})


def _jupyter_server_extension_points():
    return [{"module": "scpy_installer_save_bridge"}]


def _load_jupyter_server_extension(serverapp):
    from .assistant_service import AssistantSelectedDataHandler
    from .assistant_service import AssistantDirectoriesHandler, AssistantAnalysisHandler, AssistantGalleryHandler
    from .assistant_service import AssistantDecisionHandler
    from .assistant_service import AssistantTrashHandler
    from .assistant_service import AssistantVariantHandler
    from .assistant_service import AssistantStudiesHandler
    from .assistant_service import StudyService
    from .guide_service import AssistantGuidesHandler
    from .guide_service import GuideService
    from .active_context import ActiveContextService, AssistantContextHandler
    from .notebook_save import ConditionalNotebookSave, NotebookSaveHandler

    application = serverapp.web_app
    application.settings["scpy_save_coordinator"] = SaveCoordinator(RestartStore(Path(serverapp.runtime_dir) / "scpy-restart"), lambda: ensure_ai_idle(application.settings))
    application.settings["scpy_stop_server"] = serverapp.stop
    prefix = url_path_join(application.settings["base_url"], "scpy-installer-save")
    application.add_handlers(".*$", [(prefix + r"/ws", SaveSocket), (prefix + r"/(save|prepare-manual|commit|checkpoint|park|stop|cancel|capabilities)", SaveHandler),
                                     (prefix + r"/restarting", RestartPageHandler), (prefix + r"/checkpoint/([A-Za-z0-9_-]{32})", RestartCheckpointHandler),
                                     (prefix + r"/state", RestartStateHandler)])
    application.settings["scpy_study_service"] = StudyService(serverapp.root_dir)
    application.settings["scpy_notebook_save"] = ConditionalNotebookSave(serverapp.contents_manager)
    application.add_handlers(".*$", [(prefix + r"/notebook", NotebookSaveHandler)])
    assistant_prefix = url_path_join(application.settings["base_url"], "scpy-assistant", "studies")
    application.add_handlers(".*$", [(assistant_prefix, AssistantStudiesHandler)])
    trash_prefix = url_path_join(application.settings["base_url"], "scpy-assistant", "trash-study")
    application.add_handlers(".*$", [(trash_prefix, AssistantTrashHandler)])
    variant_prefix = url_path_join(application.settings["base_url"], "scpy-assistant", "variants")
    application.add_handlers(".*$", [(variant_prefix, AssistantVariantHandler)])
    decision_prefix = url_path_join(application.settings["base_url"], "scpy-assistant", "decisions")
    application.add_handlers(".*$", [(decision_prefix, AssistantDecisionHandler)])
    directory_prefix = url_path_join(application.settings["base_url"], "scpy-assistant", "directories")
    application.add_handlers(".*$", [(url_path_join(application.settings["base_url"], "scpy-assistant", "analysis"), AssistantAnalysisHandler)])
    application.add_handlers(".*$", [(url_path_join(application.settings["base_url"], "scpy-assistant", "gallery"), AssistantGalleryHandler)])
    application.add_handlers(".*$", [(directory_prefix, AssistantDirectoriesHandler)])
    application.add_handlers(".*$", [(url_path_join(application.settings["base_url"], "scpy-assistant", "selected-data"), AssistantSelectedDataHandler)])
    application.settings["scpy_guide_service"] = GuideService(application.settings["scpy_study_service"])
    application.settings["scpy_active_context"] = ActiveContextService(application.settings["scpy_guide_service"])
    application.add_handlers(".*$", [(url_path_join(application.settings["base_url"], "scpy-assistant", "active-context"), AssistantContextHandler)])
    guide_prefix = url_path_join(application.settings["base_url"], "scpy-assistant", "guides")
    application.add_handlers(".*$", [(guide_prefix + r"(?:/([a-z][a-z0-9-]*))?", AssistantGuidesHandler)])

    from .standalone_agent import start_project_agent

    start_project_agent(serverapp)
