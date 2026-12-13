"""JupyterLab adapter for operations against a notebook shared in the browser."""

import asyncio
import ipaddress
import json
from urllib.parse import urlsplit
from uuid import uuid4

from jupyter_core.utils import ensure_async
from jupyter_server.auth.decorator import ws_authenticated
from jupyter_server.base.handlers import JupyterHandler
from jupyter_server.base.websocket import WebSocketMixin
from tornado import web
from tornado.websocket import WebSocketHandler

from .external_agent import StudyContext


class NotebookRelay:
    def __init__(self, workspace, read_grant):
        self.workspace = workspace
        self.read_grant = read_grant
        self.browsers = {}
        self.pending = {}

    def matching(self, binding, notebook, grant):
        return [peer for peer, target in self.browsers.items()
                if target == (binding.identity, notebook, grant["token"])]

    def shared_status(self, binding, notebook, grant):
        count = len(self.matching(binding, notebook, grant))
        return "shared" if count == 1 else "ambiguous" if count else "unshared"

    async def request(self, binding, notebook, request, grant):
        matches = self.matching(binding, notebook, grant)
        if len(matches) != 1:
            return {"status": "notebook_ambiguous" if matches else "notebook_unbound", "notebook": notebook}
        if len(self.pending) >= 16:
            raise ValueError("Too many notebook operations are pending.")
        peer = matches[0]
        identifier = uuid4().hex
        future = asyncio.get_running_loop().create_future()
        self.pending[identifier] = (peer, future, grant["token"], request.get("action"))
        try:
            await peer.write_message({"id": identifier, "request": request})
            result = await asyncio.wait_for(future, timeout=100)
            if (self.browsers.get(peer) != (binding.identity, notebook, grant["token"])
                    or binding.notebook_target()["notebook"] != notebook
                    or self.read_grant().get("token") != grant["token"]):
                return {"status": "unavailable"}
            return result
        except (OSError, ValueError, TimeoutError):
            return {"status": "unknown"}
        finally:
            self.pending.pop(identifier, None)


class NotebookRelaySocket(WebSocketMixin, WebSocketHandler, JupyterHandler):
    @ws_authenticated
    async def get(self):
        if (urlsplit("//" + self.request.host).hostname not in ("127.0.0.1", "localhost", "::1")
                or not ipaddress.ip_address(self.request.remote_ip).is_loopback):
            raise web.HTTPError(403)
        if not await ensure_async(self.authorizer.is_authorized(self, self.current_user, "write", "contents")):
            raise web.HTTPError(403)
        await super().get()

    def open(self):
        super().open()
        relay = self.settings["scpy_notebook_relay"]
        try:
            path = self.get_query_argument("notebook")
            folder, _, _ = path.rpartition("/")
            binding = StudyContext(relay.workspace, folder)
            if binding.notebook_target()["notebook"] != path:
                raise ValueError("Notebook does not match the study.")
            token = relay.read_grant()["token"]
        except (KeyError, ValueError, OSError, web.HTTPError):
            self.close(1008, "Open a study notebook and enable local MCP.")
            return
        relay.browsers[self] = (binding.identity, path, token)
        self.write_message({"study_id": binding.identity})

    def on_message(self, message):
        relay = self.settings["scpy_notebook_relay"]
        try:
            response = json.loads(message)
            request = relay.pending.get(response.get("id"))
            if not request or request[0] is not self or request[1].done():
                return
            if response.get("confirmation") is True and request[3] == "delete_cell":
                try:
                    grant = relay.read_grant()
                    allowed = grant.get("token") == request[2] and grant.get("edit") is True
                except (OSError, ValueError):
                    allowed = False
                self.write_message({"id": response["id"], "allow": allowed})
            elif isinstance(response.get("result"), dict):
                request[1].set_result(response["result"])
        except (ValueError, AttributeError, TypeError):
            self.close(1003, "Invalid notebook response")

    def on_close(self):
        relay = self.settings["scpy_notebook_relay"]
        relay.browsers.pop(self, None)
        for peer, future, _, _ in relay.pending.values():
            if peer is self and not future.done():
                future.set_result({"status": "unknown"})
