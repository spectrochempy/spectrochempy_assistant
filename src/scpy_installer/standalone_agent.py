"""A project-scoped local MCP relay for the independent JupyterLab extension."""

import hmac
import json
import os
import re
import secrets
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from uuid import uuid4

from jupyter_server.utils import url_path_join
from tornado import web
from tornado.httpserver import HTTPServer
from tornado.netutil import bind_sockets

from .assistant_service import StudyService
from .external_agent import StudyContext
from .standalone import MARKER


def project_directory(project):
    project = Path(project).resolve()
    service = StudyService(project / "workspace")
    service._root()
    if not (project / MARKER).is_file() or (project / ".spectrochempy-workspace.json").exists():
        raise ValueError("Choose an independent Assistant project.")
    config = project / "config"
    if config.is_symlink() or not config.is_dir():
        raise ValueError("The project configuration directory must be local and unlinked.")
    return config


def private_record(path):
    if path.is_symlink() or not path.is_file() or (os.name == "posix" and path.stat().st_mode & 0o077):
        raise ValueError("The project MCP record is missing or has unsafe permissions.")
    with path.open(encoding="utf-8") as file:
        record = json.loads(file.read(4096))
    if not isinstance(record, dict):
        raise ValueError("Invalid project MCP record.")
    return record


def write_record(path, value):
    temporary = path.with_name("." + path.name + "-" + uuid4().hex)
    try:
        with os.fdopen(os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="utf-8") as file:
            json.dump(value, file)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def relay_proof(token, role, generation, port, challenge, content=b""):
    prefix = f"{role}:{generation}:{port}:{challenge}:".encode()
    return hmac.new(token.encode(), prefix + content, "sha256").hexdigest()


class ProjectAgent:
    def __init__(self, project, config, notebook_relay=None):
        self.workspace = project / "workspace"
        self.config = config
        self.handles = {}
        self.readonly_handles = set()
        self.notebook_relay = notebook_relay
        self.token = None

    def current_grant(self):
        try:
            grant = private_record(self.config / "mcp-access.json")
            token = grant["token"]
            if not isinstance(token, str):
                raise ValueError("Invalid project MCP grant.")
        except (OSError, KeyError, ValueError):
            grant = {}
            token = None
        if token != self.token:
            self.handles.clear()
            self.readonly_handles.clear()
            self.token = token
        return grant if token else None

    def authenticate(self, authorization, generation, port, challenge, body):
        grant = self.current_grant()
        if grant is None:
            return None
        expected = relay_proof(grant["token"], "request", generation, port, challenge, body)
        return grant if hmac.compare_digest(authorization.encode(), ("Bearer " + expected).encode()) else None

    def capabilities(self, grant, binding=None, notebook=None):
        relay = self.notebook_relay
        result = {"saved_context": True, "live_notebook": relay is not None,
                  "edit": bool(relay and grant.get("edit") is True),
                  "execute": bool(relay and grant.get("execute") is True)}
        if binding:
            result["document"] = relay.shared_status(binding, notebook, grant) if relay else "unavailable"
        return result

    def _studies(self):
        service = StudyService(self.workspace)
        service._root()
        studies = []
        for folder in sorted((self.workspace / "studies").iterdir()):
            try:
                study = service._item(folder)
                binding = StudyContext(self.workspace, study["folder"])
            except (ValueError, OSError):
                continue
            studies.append({**study, "study_id": binding.identity, "name": folder.name})
        return studies

    def _select_study(self, query, selector, *, trim_query=False):
        if not isinstance(query, str) or selector not in ("auto", "id", "title"):
            raise ValueError("Provide the study title or ID.")
        if trim_query:
            query = query.strip()
        studies = self._studies()
        if selector == "id":
            matches = [item for item in studies if query == item["study_id"]]
        else:
            matches = [item for item in studies if
                       (selector == "auto" and query in (item["study_id"], item["name"]))
                       or query.casefold() == item["title"].casefold()]
        if len(matches) != 1:
            raise ValueError("Choose one exact study ID from list_studies.")
        item = matches[0]
        return item, StudyContext(self.workspace, item["folder"], item["study_id"])

    def dispatch_saved(self, request, grant):
        if not isinstance(request, dict):
            raise ValueError("Invalid MCP request.")
        action = request.get("action")
        if action == "get_study_context" and request.get("include_live_revision") is True:
            raise ValueError("Live notebook context requires the running JupyterLab project.")
        if action == "connect":
            return {"status": "connected", "workspace_selected": True,
                    "mode": "jupyterlab" if self.notebook_relay else "saved",
                    "live_notebook": self.notebook_relay is not None}
        if action == "get_agent_capabilities" and request.get("study_id") is not None:
            if request.get("handle") is not None:
                raise ValueError("Provide either a study ID or a study handle.")
            _, binding = self._select_study(request["study_id"], "id")
            return self.capabilities(grant, binding, binding.notebook_target()["notebook"])
        if action == "get_agent_capabilities" and request.get("handle") is None:
            return self.capabilities(grant)
        if action == "list_studies":
            return {"studies": [{key: study[key] for key in ("study_id", "name", "title", "notebook")}
                                for study in self._studies()]}
        if action in ("open_study", "bind_study"):
            if action == "bind_study":
                item, binding = self._select_study(request.get("study_id"), "id")
                target = binding.notebook_target()
                for existing, (bound, notebook) in self.handles.items():
                    if (existing in self.readonly_handles and bound.identity == binding.identity
                            and bound.study == binding.study and notebook == target["notebook"]):
                        return {**target, "title": item["title"], "study_handle": existing}
                if len(self.handles) >= 512:
                    raise ValueError("Too many study handles. Restart the local project MCP session.")
            else:
                item, binding = self._select_study(request.get("study"), request.get("selector", "auto"), trim_query=True)
            if len(self.handles) >= 512:
                oldest = next(iter(self.handles))
                self.handles.pop(oldest)
                self.readonly_handles.discard(oldest)
            handle = uuid4().hex
            self.handles[handle] = (binding, item["notebook"])
            if action == "bind_study":
                self.readonly_handles.add(handle)
            return {**binding.notebook_target(), "title": item["title"], "study_handle": handle}
        binding, notebook = self.study_binding(request)
        handle = request["handle"]
        if handle in self.readonly_handles and action not in ("get_agent_capabilities", "get_study_context", "read_study_notes"):
            raise ValueError("This study handle only permits scientific reading.")
        if action == "get_agent_capabilities":
            return self.capabilities(grant, binding, notebook)
        if action in ("list_notebook_runs", "read_notebook_run", "compare_notebook_runs"):
            return {**binding.run_history(request), "study_handle": handle}
        if action == "read_study_project":
            return {**binding.project_evidence(request), "study_handle": handle}
        if action == "get_study_context":
            include_project = request.get("include_project") is True
            if include_project and handle in self.readonly_handles:
                raise ValueError("Use open_study to read Project evidence.")
            return {**binding.snapshot(include_notes_revision=request.get("include_notes_revision") is True,
                                       include_project=include_project),
                    "study_handle": handle}
        if action == "read_study_notes":
            return {**binding.read_notes(request.get("offset", 0)), "study_handle": handle}
        if action == "propose_study_note":
            proposal = binding.preview_note(request.get("expected_notes_revision"), request.get("text"),
                                            request.get("reference_kind"), request.get("reference"))
            return {**proposal, "study": binding.study, "study_handle": handle}
        if action == "preview_study_workflow":
            return {**binding.preview_workflow(request.get("expected_context_revision"), request.get("guides")),
                    "study_handle": handle}
        raise ValueError("This MCP operation is unavailable in the independent extension.")

    def study_binding(self, request):
        handle = request.get("handle")
        if not isinstance(handle, str) or handle not in self.handles:
            raise ValueError("The study handle expired. Use open_study again.")
        binding, notebook = self.handles[handle]
        if binding.notebook_target()["notebook"] != notebook:
            raise ValueError("The study notebook changed. Use open_study again.")
        return binding, notebook

    async def dispatch(self, request, grant):
        if not isinstance(request, dict):
            raise ValueError("Invalid MCP request.")
        action = request.get("action")
        if action == "get_study_context" and request.get("include_live_revision") is True:
            handle = request.get("handle")
            binding, notebook = self.study_binding(request)
            if handle not in self.readonly_handles:
                raise ValueError("Use bind_study for a scoped scientific check.")
            include_notes = request.get("include_notes_revision") is True
            versions = binding.scientific_file_versions(include_notes)
            saved = self.dispatch_saved({**request, "include_live_revision": False}, grant)
            live = await self.dispatch({"action": "read_open_notebook", "handle": handle, "offset": 0}, grant)
            checked_binding, _ = self.study_binding(request)
            changed = checked_binding is not binding or versions != binding.scientific_file_versions(include_notes)
            shared = self.notebook_relay and self.capabilities(grant, binding, notebook).get("document") == "shared"
            current_grant = self.current_grant()
            if not shared or current_grant is None or current_grant.get("token") != grant.get("token"):
                return {**saved, "live_status": "unavailable"}
            return {**saved, "scope_changed": changed,
                    "live_status": live.get("status"), "live_revision": live.get("revision")}
        edit = ("insert_cell", "update_cell", "delete_cell", "save_notebook")
        live = (*edit, "execute_cell", "get_cell_outputs", "inspect_kernel", "lookup_api",
                "read_open_notebook", "read_notebook_cell")
        if action not in live:
            return self.dispatch_saved(request, grant)
        binding, notebook = self.study_binding(request)
        scoped = request["handle"] in self.readonly_handles
        if scoped and action not in ("lookup_api", "read_open_notebook", "read_notebook_cell"):
            raise ValueError("This study handle only permits scientific reading.")
        if scoped and action == "read_notebook_cell" and request.get("output") is not None:
            raise ValueError("This study handle only permits reading cell source.")
        right = "edit" if action in edit else "execute" if action == "execute_cell" else None
        if right and grant.get(right) is not True:
            raise ValueError(f"This operation requires explicit {right} permission for the project.")
        if not self.notebook_relay:
            return {"status": "live_notebook_unavailable"}
        result = await self.notebook_relay.request(binding, notebook, request, grant)
        if scoped and action == "read_open_notebook" and isinstance(result.get("cells"), list):
            result = {**result, "cells": [
                {"index": cell["index"], "type": cell["type"]} for cell in result["cells"]
            ]}
        return {**result, "study": binding.study, "study_handle": request["handle"], "notebook": notebook}


class LocalAgentHandler(web.RequestHandler):
    def initialize(self, relay, port, generation):
        self.relay = relay
        self.port = port
        self.generation = generation

    def challenge(self):
        value = self.request.headers.get("X-Scpy-Challenge", "")
        if (self.request.host != f"127.0.0.1:{self.port}" or self.request.headers.get("Origin")
                or not re.fullmatch(r"[a-f0-9]{64}", value)):
            raise web.HTTPError(403)
        self.set_header("Cache-Control", "no-store")
        return value

    def get(self):
        challenge = self.challenge()
        grant = self.relay.current_grant()
        if grant is None:
            raise web.HTTPError(403)
        self.finish({"proof": relay_proof(grant["token"], "peer", self.generation, self.port, challenge)})

    async def post(self):
        challenge = self.challenge()
        grant = self.relay.authenticate(self.request.headers.get("Authorization", ""),
                                        self.generation, self.port, challenge, self.request.body)
        if grant is None:
            raise web.HTTPError(403)
        try:
            request = json.loads(self.request.body)
            result = {"result": await self.relay.dispatch(request, grant)}
        except ValueError as exc:
            result = {"error": str(exc)}
        except OSError:
            result = {"error": "The project is unavailable. Reopen it in JupyterLab."}
        body = json.dumps(result).encode()
        current = self.relay.current_grant()
        if current is None or not hmac.compare_digest(current["token"].encode(), grant["token"].encode()):
            raise web.HTTPError(403)
        self.set_header("Content-Type", "application/json")
        self.set_header("X-Scpy-Proof", relay_proof(grant["token"], "reply", self.generation, self.port, challenge, body))
        self.finish(body)


def start_project_agent(serverapp):
    workspace = Path(serverapp.root_dir).resolve()
    if not (workspace.parent / MARKER).is_file() or serverapp.ip not in ("127.0.0.1", "localhost", "::1"):
        return
    try:
        config = project_directory(workspace.parent)
    except ValueError:
        return
    if workspace != config.parent / "workspace":
        return
    from .jupyter_notebook_agent import NotebookRelay, NotebookRelaySocket, attest_notebook_loads

    notebook_relay = NotebookRelay(workspace, lambda: private_record(config / "mcp-access.json"))
    relay = ProjectAgent(workspace.parent, config, notebook_relay)
    application = serverapp.web_app
    socket_path = url_path_join(application.settings["base_url"], "scpy-assistant", "agent-notebook")
    generation = secrets.token_hex(32)
    sockets = []
    try:
        sockets = bind_sockets(0, address="127.0.0.1")
        port = sockets[0].getsockname()[1]
        listener = HTTPServer(web.Application([
            (r"/assistant", LocalAgentHandler, {"relay": relay, "port": port, "generation": generation}),
        ]), max_body_size=300000)
        write_record(config / "mcp-endpoint.json", {"port": port, "generation": generation})
        listener.add_sockets(sockets)
    except OSError:
        for sock in sockets:
            sock.close()
        serverapp.log.warning("Assistant could not initialize local MCP. Studies remain available in JupyterLab.")
        return
    attest_notebook_loads(serverapp.contents_manager, workspace)
    application.settings["scpy_notebook_relay"] = notebook_relay
    application.add_handlers(".*$", [(socket_path, NotebookRelaySocket)])


class ProjectConnection:
    def __init__(self, config):
        self.config = config
        self.token = None

    def connect(self):
        return self.request("connect")

    def request(self, action, **arguments):
        try:
            token = private_record(self.config / "mcp-access.json")["token"]
            if not isinstance(token, str):
                raise ValueError("Invalid local grant.")
        except (OSError, KeyError, ValueError):
            raise RuntimeError("Project MCP access is disabled or was revoked. Enable access to reconnect.") from None
        if self.token is None:
            self.token = token
        if not hmac.compare_digest(token.encode(), self.token.encode()):
            raise RuntimeError("Project MCP access was revoked. Restart the client.")
        try:
            info = private_record(self.config / "mcp-endpoint.json")
            port, generation = info["port"], info["generation"]
            if type(port) is not int or not 1 <= port <= 65535 or not isinstance(generation, str):
                raise ValueError("Invalid endpoint.")
            challenge = secrets.token_hex(32)
            headers = {"X-Scpy-Challenge": challenge}
            connection = HTTPConnection("127.0.0.1", port, timeout=110)
            try:
                connection.request("GET", "/assistant", headers=headers)
                handshake = connection.getresponse()
                expected = relay_proof(token, "peer", generation, port, challenge)
                offered = json.loads(handshake.read(4096)).get("proof")
                if handshake.status != 200 or not isinstance(offered, str) or not hmac.compare_digest(offered.encode(), expected.encode()):
                    raise ValueError("The relay could not be authenticated.")
                # Keep the authenticated stream; never reconnect to a newly occupied port.
                connection.auto_open = False
                body = json.dumps({"action": action, **arguments}).encode()
                proof = relay_proof(token, "request", generation, port, challenge, body)
                connection.request("POST", "/assistant", body,
                                   {**headers, "Authorization": "Bearer " + proof, "Content-Type": "application/json"})
                response = connection.getresponse()
                if response.status == 403:
                    raise RuntimeError("Project MCP access was revoked.")
                payload = response.read(2_000_000)
                expected = relay_proof(token, "reply", generation, port, challenge, payload)
                offered = response.getheader("X-Scpy-Proof", "")
                if response.status != 200 or not hmac.compare_digest(offered.encode(), expected.encode()):
                    raise ValueError("The relay response could not be authenticated.")
                result = json.loads(payload)
            finally:
                connection.close()
        except (OSError, HTTPException, ValueError, KeyError, AttributeError) as exc:
            raise RuntimeError("Start local JupyterLab in the project workspace and enable MCP access.") from exc
        if "error" in result:
            raise RuntimeError(result["error"])
        return result["result"]



class SavedProjectConnection:
    """Expose the saved study service directly, without opening JupyterLab."""

    def __init__(self, config):
        self.service = ProjectAgent(config.parent, config)
        self.token = None

    def connect(self):
        return self.request("connect")

    def request(self, action, **arguments):
        grant = self.service.current_grant()
        if grant is None:
            raise RuntimeError("Enable local MCP access for the project.")
        token = grant["token"]
        if self.token is None:
            self.token = token
        if not hmac.compare_digest(token.encode(), self.token.encode()):
            raise RuntimeError("Project MCP access was revoked. Restart the client.")
        result = self.service.dispatch_saved({"action": action, **arguments}, grant)
        current = self.service.current_grant()
        if current is None or not hmac.compare_digest(current["token"].encode(), token.encode()):
            raise RuntimeError("Project MCP access was revoked. Restart the client.")
        return result

def run_mcp_command(project, operation, *, edit=False, execute=False, saved_only=False):
    config = project_directory(project)
    if operation == "enable":
        write_record(config / "mcp-access.json", {"token": secrets.token_hex(32), "edit": edit, "execute": execute})
        print("Enabled local MCP access for this project.")
    elif operation == "revoke":
        (config / "mcp-access.json").unlink(missing_ok=True)
        print("Revoked local MCP access for this project.")
    else:
        from .connected_agent import serve_connection
        connection = SavedProjectConnection(config) if saved_only else ProjectConnection(config)
        serve_connection(connection, desktop=False, live=not saved_only)
