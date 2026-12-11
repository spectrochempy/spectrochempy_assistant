"""Authenticated study endpoints, sharing the installer's study file engine."""

import asyncio
import json
import os
import re
import threading
import uuid
from importlib import metadata
from pathlib import Path

from jupyter_server.auth.decorator import authorized
from jupyter_server.base.handlers import APIHandler
from tornado import web

from .desktop_examples import add_demo_material
from .study_files import KIND
from .study_files import create_study_files
from .study_files import study_documents


class StudyService:
    def __init__(self, workspace):
        self.workspace = Path(workspace).resolve()
        self.creating = False
        self.chat_lock = threading.Lock()

    def _root(self):
        root = self.workspace.parent
        marker = root / ".spectrochempy-workspace.json"
        kind = "spectrochempy-workspace-prototype-v1"
        if not marker.exists() and not marker.is_symlink():
            marker = root / ".spectrochempy-assistant-project.json"
            kind = "spectrochempy-assistant-project-v1"
        if marker.is_symlink():
            raise ValueError("The workspace marker must not be a symbolic link")
        try:
            record = json.loads(marker.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise ValueError("Open JupyterLab from a configured SpectroChemPy workspace, or run spectrochempy-assistant-project init NEW_FOLDER and open NEW_FOLDER/workspace") from None
        if not isinstance(record, dict) or record.get("kind") != kind or record.get("status") != "ready" or record.get("root") != str(root) or self.workspace != root / "workspace":
            raise ValueError("This Jupyter server is not running from a ready SpectroChemPy workspace")
        if (self.workspace / "studies").is_symlink():
            raise ValueError("The studies folder must not be a symbolic link")
        return self.workspace

    def _item(self, folder):
        if folder.is_symlink() or folder.resolve().parent != (self.workspace / "studies").resolve():
            raise ValueError("Study folder must stay inside this workspace")
        record = json.loads((folder / "study.json").read_text(encoding="utf-8"))
        if not isinstance(record, dict) or record.get("kind") != KIND or not isinstance(record.get("title"), str):
            raise ValueError("Study metadata is not recognized")
        documents = study_documents(folder, record)
        prefix = folder.relative_to(self.workspace).as_posix()
        mode = record.get("data_mode")
        return {"folder": prefix, "title": record["title"], "language": record.get("language", "en"),
                "notebook": prefix + "/" + documents["notebook"], "notes": prefix + "/" + documents["notes"],
                "data": prefix + "/data" if mode != "external-path" else None,
                "data_mode": mode, "data_available": (folder / "data").is_dir() if mode != "external-path" else None}

    def default_data_dir(self):
        """Use the scientific environment's public preference, without changing it."""
        try:
            import spectrochempy as scp
            return str(scp.preferences.datadir)
        except (ImportError, AttributeError, OSError):
            return None

    def list(self):
        self._root()
        studies = []
        skipped = 0
        for folder in sorted((self.workspace / "studies").glob("*")):
            if not folder.is_dir():
                continue
            try:
                studies.append(self._item(folder))
            except (OSError, ValueError):
                skipped += 1
        try:
            version = metadata.version("spectrochempy")
        except metadata.PackageNotFoundError:
            version = "not installed"
        try:
            metadata.version("spectrochempy-nmr")
            nmr = True
        except metadata.PackageNotFoundError:
            nmr = False
        try:
            directory = self.workspace.parent / "connectors"
            record = directory / "state.json"
            if directory.is_symlink() or record.is_symlink() or record.stat().st_size > 131072:
                raise ValueError("Connector state unavailable")
            connectors = json.loads(record.read_text(encoding="utf-8"))
            if not isinstance(connectors, dict) or not isinstance(connectors.get("agents"), list):
                raise ValueError("Connector state unavailable")
            agents = [name for name in connectors["agents"] if isinstance(name, str) and name in {"codex", "claude", "mistral", "opencode"}] if connectors.get("kind") == "spectrochempy-private-connectors-v1" and connectors.get("status") == "ready" else []
        except (OSError, ValueError):
            agents = []
        return {"agents": agents, "studies": studies, "skipped": skipped, "spectrochempy": version, "platform": os.name,
                "default_data_dir": self.default_data_dir(), "workspace_path": str(self.workspace), "nmr": nmr}

    def create(self, values):
        self._root()
        if not isinstance(values, dict) or set(values) - {"title", "language", "data_dir", "link_data", "demo"}:
            raise ValueError("Provide a study title, language and optional data folder")
        if not isinstance(values.get("title"), str) or not isinstance(values.get("language", "en"), str) or values.get("language", "en") not in {"en", "fr"}:
            raise ValueError("Provide a title and an English or French document language")
        if not isinstance(values.get("link_data", True), bool) or (values.get("data_dir") is not None and not isinstance(values["data_dir"], str)):
            raise ValueError("Invalid data folder options")
        if values.get("data_dir") and not Path(values["data_dir"]).is_absolute():
            raise ValueError("Use an absolute data folder path, or leave the field empty")
        demo = values.get("demo", False)
        if not isinstance(demo, bool) or (demo and values.get("data_dir")):
            raise ValueError("The FTIR example uses its own synthetic data.")
        packages = [{"name": dist.name, "version": dist.version} for dist in metadata.distributions()]
        folder = create_study_files(self.workspace, values["title"], packages, language=values.get("language", "en"),
                                    data_dir=values.get("data_dir") or None, link_data=values.get("link_data", True),
                                    starter=add_demo_material if demo else None)
        return self._item(folder)

    def preferred_ai(self, values=None):
        self._root()
        path = self.workspace.parent / "config" / "assistant-ai.json"
        if not path.parent.resolve().is_relative_to(self.workspace.parent):
            raise ValueError("AI preferences must stay inside this workspace")
        if path.is_symlink():
            raise ValueError("The AI preference file must not be a symbolic link")
        if values is None:
            if not path.exists():
                return {"persona_id": None, "name": None}
            values = json.loads(path.read_text(encoding="utf-8"))
        if (not isinstance(values, dict) or set(values) != {"persona_id", "name"}
                or not isinstance(values.get("persona_id"), str)
                or len(values["persona_id"]) > 250
                or not re.fullmatch(r"jupyter-ai-personas::[A-Za-z0-9_-]+::[A-Za-z0-9_]+", values["persona_id"])
                or not isinstance(values.get("name"), str) or not 1 <= len(values["name"]) <= 100):
            raise ValueError("Choose an installed AI persona; no account details are stored")
        return {"persona_id": values["persona_id"], "name": values["name"]}

    def remember_ai(self, values):
        if values is None:
            raise ValueError("Choose an installed AI persona")
        with self.chat_lock:
            result = self.preferred_ai(values)
            path = self.workspace.parent / "config" / "assistant-ai.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.parent.resolve().is_relative_to(self.workspace.parent):
                raise ValueError("AI preferences must stay inside this workspace")
            temporary = path.with_name("assistant-ai-" + uuid.uuid4().hex + ".new")
            try:
                temporary.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)
            return result

    def directories(self, values):
        """Browse server-side directories only; never read measurement files."""
        self._root()
        if not isinstance(values, dict) or set(values) - {"path"} or not isinstance(values.get("path", ""), str):
            raise ValueError("Provide a directory path on the Jupyter server")
        requested = Path(values.get("path") or str(Path.home())).expanduser()
        if not requested.is_absolute():
            raise ValueError("Use an absolute directory path on the Jupyter server")
        path = requested.resolve(strict=True)
        if not path.is_dir():
            raise ValueError("Choose a directory, not a file")
        folders = []
        for child in path.iterdir():
            try:
                if child.is_dir():
                    folders.append({"name": child.name, "path": str(child)})
            except OSError:
                continue
        folders.sort(key=lambda item: item["name"].casefold())
        return {"path": str(path), "parent": str(path.parent), "home": str(Path.home()),
                "folders": folders[:1000], "truncated": len(folders) > 1000}

    def selected_data(self, values):
        """Prepare cells for a user-selected path; never read spectra or write files."""
        self._root()
        if (not isinstance(values, dict) or set(values) != {"study", "path", "source"}
                or not isinstance(values.get("path"), str) or not values["path"]
                or values["source"] not in {"browser", "server"}):
            raise ValueError("Choose one file or folder on the Jupyter server")
        study = values["study"]
        if (not isinstance(study, str) or not re.fullmatch(r"studies/[A-Za-z0-9][A-Za-z0-9._-]*", study)
                or study.split("/")[-1] in {".", ".."}):
            raise ValueError("Choose an existing study from this workspace")
        folder = self.workspace / study
        item = self._item(folder)
        supplied = values["path"]
        if values["source"] == "browser":
            if "\\" in supplied or any(part in {"", ".", ".."} for part in supplied.split("/")) or ":" in supplied:
                raise ValueError("Choose a relative path from the Jupyter file browser")
            path = self.workspace / supplied
        else:
            path = Path(supplied).expanduser()
            if not path.is_absolute():
                raise ValueError("Use an absolute path on the Jupyter server")
        resolved = path.resolve(strict=True)
        if not (resolved.is_file() or resolved.is_dir()):
            raise ValueError("Choose a regular file or directory")
        config_path = folder / "config.local.json"
        if config_path.is_symlink():
            raise ValueError("The study data configuration must not be a symbolic link")
        config = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(config, dict) or not isinstance(config.get("data_dir"), str):
            raise ValueError("Check data_dir in config.local.json first")
        data_root = (folder / config["data_dir"]).resolve()
        # Prefer the study's portable data mapping, including external-path mode.
        if resolved.is_relative_to(data_root):
            suffix = resolved.relative_to(data_root).as_posix()
            path_code = ('import json\n\nwith open("config.local.json", encoding="utf-8") as handle:\n'
                         '    local = json.load(handle)\n\nselected_data_path = local["data_dir"]')
            if suffix != ".":
                path_code += " + " + repr("/" + suffix)
        else:
            try:
                relative = os.path.relpath(path, folder)
            except ValueError:  # Different Windows drives.
                relative = str(path)
            path_code = "selected_data_path = " + repr(relative.replace(os.sep, "/"))
        path_code += "\n"
        fr = item["language"] == "fr"
        note = ("## Données sélectionnées\n\nCellule ajoutée sur demande, sans exécution. Les données originales et les autres cellules sont conservées. Vérifier le format et les options avant la lecture."
                if fr else "## Selected data\n\nAdded on request, without execution. Original data and other cells are preserved. Check the format and options before reading.")
        options = [{"id": "path", "label": "Path only — choose the reader later", "code": path_code + "selected_data_path"}]
        if resolved.is_file() and resolved.suffix.lower() in {".spa", ".spg", ".jdx", ".dx", ".scp"}:
            try:
                metadata.version("spectrochempy")
            except metadata.PackageNotFoundError:
                pass
            else:
                options.append({"id": "scp", "label": "SpectroChemPy reader — selected file only",
                                "code": "import spectrochempy as scp\n\n" + path_code + "\nselected_spectrum = scp.read(selected_data_path)\nselected_spectrum"})
        candidates = ([resolved / name for name in ("fid", "ser") if (resolved / name).is_file()]
                      if resolved.is_dir() else [resolved] if resolved.name in {"fid", "ser"} else [])
        try:
            metadata.version("spectrochempy-nmr")
        except metadata.PackageNotFoundError:
            candidates = []
        for candidate in candidates:
            if not (candidate.parent / "acqus").is_file():
                continue
            code = path_code
            if resolved.is_dir():
                code += "selected_data_path += " + repr("/" + candidate.name) + "\n"
            options.append({"id": candidate.name, "label": f"Bruker TopSpin {candidate.name} — no digital-filter or DC correction",
                            "code": "import spectrochempy as scp\n\n" + code + '\nselected_spectrum = scp.nmr.read(\n    selected_data_path, protocol="topspin",\n    remove_digital_filter=False, remove_dc_offset=False,\n)\nselected_spectrum'})
        return {"study": study, "notebook": item["notebook"], "path": supplied,
                "kind": "folder" if resolved.is_dir() else "file", "markdown": note, "options": options}

    def chat_context(self, study):
        self._root()
        if not isinstance(study, str) or "\\" in study:
            raise ValueError("Choose an existing study from this workspace")
        parts = study.split("/")
        if len(parts) != 2 or parts[0] != "studies" or parts[1] in {"", ".", ".."}:
            raise ValueError("Choose an existing study from this workspace")
        folder = self.workspace / study
        item = self._item(folder)
        record = json.loads((folder / "study.json").read_text(encoding="utf-8"))
        language = "French" if item["language"] == "fr" else "English"
        context = (
            f"Work in study `{study}` (relative to the Jupyter workspace root). "
            f"Inside that study, read `AGENTS.md`, `study.json`, `{Path(item['notes']).name}` "
            f"and `{Path(item['notebook']).name}` before making changes. "
            f"For Jupyter tools, the full notebook path is `{item['notebook']}` and notes path is `{item['notes']}`. "
            "If your working directory is already the study folder, use the document names without the study prefix.\n\n"
            f"Use {language} for notebook explanations unless I request another language. "
            "Keep raw measurements unchanged and preserve existing notebook content. "
            "Use the study notes for decisions and construction history. "
            "Check formats, units and scientific assumptions before choosing processing steps. "
            "Keep this conversation focused on this study."
        )
        return {"path": study + "/" + folder.name + ".chat", "study": study,
                "study_id": record["id"] if isinstance(record.get("id"), str) and record["id"] else study, "context": context}

    def open_chat(self, study):
        """Create one native chat on explicit request; never rewrite a history."""
        with self.chat_lock:
            result = self.chat_context(study)
            path = self.workspace / result["path"]
            if path.is_symlink():
                raise ValueError("The study chat must not be a symbolic link")
            created = False
            try:
                descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                if not path.is_file() or path.is_symlink():
                    raise ValueError("The chat path is not a regular file; nothing was overwritten") from None
                try:
                    history = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    raise ValueError("The existing chat is not recognized; nothing was overwritten") from None
                if (not isinstance(history, dict) or not isinstance(history.get("messages"), list)
                        or not all(isinstance(history.get(key), dict) for key in ("users", "attachments", "metadata"))):
                    raise ValueError("The existing chat is not recognized; nothing was overwritten")
                if (not all(isinstance(message, dict) and all(isinstance(message.get(key), str) for key in ("body", "id", "sender"))
                            and isinstance(message.get("time"), (int, float)) for message in history["messages"])
                        or not all(isinstance(user, dict) for user in history["users"].values())
                        or ("id" in history["metadata"] and not isinstance(history["metadata"]["id"], str))):
                    raise ValueError("The existing chat is not recognized; nothing was overwritten")
                associated = history["metadata"].get("spectrochempy_study_id")
                if associated is not None and associated != result["study_id"]:
                    raise ValueError("This chat belongs to another study; nothing was changed")
            else:
                with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                    json.dump({"messages": [], "users": {}, "attachments": {},
                               "metadata": {"id": uuid.uuid4().hex, "spectrochempy_study_id": result["study_id"]}},
                              handle, indent=2)
                    handle.write("\n")
                created = True
            return {**result, "created": created}


class AssistantStudyChatHandler(APIHandler):
    @web.authenticated
    @authorized(action="read", resource="contents")
    async def get(self):
        try:
            result = await asyncio.to_thread(self.settings["scpy_study_service"].chat_context, self.get_argument("study", ""))
        except (OSError, ValueError) as exc:
            raise web.HTTPError(400, str(exc)) from exc
        self.finish(result)

    @web.authenticated
    @authorized(action="write", resource="contents")
    async def post(self):
        if self.settings.get("chat_manager") is None:
            raise web.HTTPError(409, "Jupyter Chat is not enabled. Install the AI interface and restart JupyterLab.")
        values = self.get_json_body()
        if not isinstance(values, dict) or set(values) != {"study"}:
            raise web.HTTPError(400, "Choose one study to open its chat")
        try:
            result = await asyncio.to_thread(self.settings["scpy_study_service"].open_chat, values["study"])
        except PermissionError as exc:
            raise web.HTTPError(403, "The server cannot write this study chat") from exc
        except (OSError, ValueError) as exc:
            raise web.HTTPError(400, str(exc)) from exc
        self.set_status(201 if result["created"] else 200)
        self.finish(result)


class AssistantDirectoriesHandler(APIHandler):
    @web.authenticated
    @authorized(action="read", resource="contents")
    async def post(self):
        try:
            result = await asyncio.to_thread(self.settings["scpy_study_service"].directories, self.get_json_body())
        except (OSError, ValueError):
            raise web.HTTPError(400, "Cannot browse this folder. Check the server path and read permissions.") from None
        self.finish(result)


class AssistantStudiesHandler(APIHandler):
    @web.authenticated
    @authorized(action="read", resource="contents")
    async def get(self):
        try:
            result = await asyncio.to_thread(self.settings["scpy_study_service"].list)
        except ValueError as exc:
            raise web.HTTPError(400, str(exc)) from exc
        self.finish(result)

    @web.authenticated
    @authorized(action="write", resource="contents")
    async def post(self):
        service = self.settings["scpy_study_service"]
        if service.creating:
            raise web.HTTPError(409, "Another study is being created. Wait and refresh the list.")
        values = self.get_json_body()
        service.creating = True
        try:
            result = await asyncio.to_thread(service.create, values)
        except (ValueError, FileNotFoundError) as exc:
            raise web.HTTPError(400, str(exc)) from exc
        except PermissionError as exc:
            raise web.HTTPError(403, "The server cannot access the chosen workspace or data folder") from exc
        finally:
            service.creating = False
        self.set_status(201)
        self.finish(result)


class AssistantAIPreferenceHandler(APIHandler):
    @web.authenticated
    @authorized(action="read", resource="contents")
    async def get(self):
        try:
            result = await asyncio.to_thread(self.settings["scpy_study_service"].preferred_ai)
        except (OSError, ValueError) as exc:
            raise web.HTTPError(400, str(exc)) from exc
        self.finish(result)

    @web.authenticated
    @authorized(action="write", resource="contents")
    async def post(self):
        try:
            result = await asyncio.to_thread(self.settings["scpy_study_service"].remember_ai, self.get_json_body())
        except (OSError, ValueError) as exc:
            raise web.HTTPError(400, str(exc)) from exc
        self.finish(result)


class AssistantSelectedDataHandler(APIHandler):
    @web.authenticated
    @authorized(action="read", resource="contents")
    async def post(self):
        try:
            result = await asyncio.to_thread(self.settings["scpy_study_service"].selected_data, self.get_json_body())
        except (OSError, ValueError, TypeError) as exc:
            raise web.HTTPError(400, f"Cannot use selected data: {exc}") from exc
        self.finish(result)
