"""Authenticated browser save acknowledgements for the local installer."""

import asyncio
import json
import secrets

from jupyter_core.utils import ensure_async
from jupyter_server.auth.decorator import authorized
from jupyter_server.auth.decorator import ws_authenticated
from jupyter_server.base.handlers import APIHandler
from jupyter_server.base.handlers import JupyterHandler
from jupyter_server.base.websocket import WebSocketMixin
from jupyter_server.utils import url_path_join
from tornado import web
from tornado.websocket import WebSocketHandler


class SaveCoordinator:
    def __init__(self):
        self.clients = set()
        self.job = None
        self.lease = None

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
        if self.job and self.job["phase"] == "committed":
            client.close(1013, "JupyterLab is restarting")
            return
        if self.job:
            self.cancel("A browser connected during saving; retry when all tabs are ready")
        self.clients.add(client)
        client.write_message({"type": "hello", "protocol": 1})

    def leave(self, client):
        self.clients.discard(client)
        if self.job and self.job["phase"] != "committed" and client in self.job["expected"]:
            self.job["failure"] = "A browser disconnected before its saved state could be confirmed"
            self.job["event"].set()

    def receive(self, client, message):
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

    async def save(self, timeout=30):
        if self.job:
            raise RuntimeError("Another save request is already in progress")
        if not self.clients:
            raise RuntimeError("No JupyterLab browser can confirm saving. Open JupyterLab and retry, or save and close it manually.")
        job = {"id": secrets.token_urlsafe(24), "phase": "planning", "expected": set(self.clients), "plans": {}, "saved": set(), "failure": None, "event": asyncio.Event()}
        self.job = job
        try:
            self.broadcast({"type": "prepare", "id": job["id"]})
            await self.wait(job, lambda: len(job["plans"]) == len(job["expected"]), timeout)
            paths = {}
            for client, documents in job["plans"].items():
                for document in documents:
                    path_parts = document["path"].split("/")
                    if document.get("dirty") and len(path_parts) > 3 and path_parts[0] == "studies" and path_parts[2] == "data":
                        raise RuntimeError("A raw study data file has unsaved edits. Save or discard those edits manually before restarting.")
                    if document.get("dirty") and not document.get("writable"):
                        raise RuntimeError("An unsaved document is read-only; save it manually before restarting")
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

    def commit(self, ticket):
        job = self.job
        if not job or job["id"] != ticket or job["phase"] != "saved" or job["failure"] or job["expected"] != self.clients:
            raise RuntimeError("The confirmed browser state changed; retry saving before restarting")
        job["phase"] = "committed"
        self.broadcast({"type": "committed", "id": job["id"]})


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
                result = {"protocol": 2, "dirty_only": True, "protect_study_data": True}
            elif action == "save":
                result = await coordinator.save()
            elif action == "commit":
                coordinator.commit(self.get_json_body().get("ticket"))
                result = {"committed": True}
            else:
                coordinator.cancel()
                result = {"cancelled": True}
        except (RuntimeError, TimeoutError) as exc:
            raise web.HTTPError(409, str(exc) or "Browser save confirmation timed out") from exc
        self.finish(result)


def _jupyter_server_extension_points():
    return [{"module": "scpy_installer_save_bridge"}]


def _load_jupyter_server_extension(serverapp):
    from .assistant_service import AssistantDirectoriesHandler
    from .assistant_service import AssistantStudiesHandler
    from .assistant_service import StudyService
    from .guide_service import AssistantGuidesHandler
    from .guide_service import GuideService

    application = serverapp.web_app
    application.settings["scpy_save_coordinator"] = SaveCoordinator()
    prefix = url_path_join(application.settings["base_url"], "scpy-installer-save")
    application.add_handlers(".*$", [(prefix + r"/ws", SaveSocket), (prefix + r"/(save|commit|cancel|capabilities)", SaveHandler)])
    application.settings["scpy_study_service"] = StudyService(serverapp.root_dir)
    assistant_prefix = url_path_join(application.settings["base_url"], "scpy-assistant", "studies")
    application.add_handlers(".*$", [(assistant_prefix, AssistantStudiesHandler)])
    directory_prefix = url_path_join(application.settings["base_url"], "scpy-assistant", "directories")
    application.add_handlers(".*$", [(directory_prefix, AssistantDirectoriesHandler)])
    application.settings["scpy_guide_service"] = GuideService(application.settings["scpy_study_service"])
    guide_prefix = url_path_join(application.settings["base_url"], "scpy-assistant", "guides")
    application.add_handlers(".*$", [(guide_prefix + r"(?:/([a-z][a-z0-9-]*))?", AssistantGuidesHandler)])
