"""Authenticated study endpoints, sharing the installer's study file engine."""

import asyncio
import json
import os
from importlib import metadata
from pathlib import Path

from jupyter_server.auth.decorator import authorized
from jupyter_server.base.handlers import APIHandler
from tornado import web

from .study_files import KIND
from .study_files import create_study_files
from .study_files import study_documents


class StudyService:
    def __init__(self, workspace):
        self.workspace = Path(workspace).resolve()
        self.creating = False

    def _root(self):
        root = self.workspace.parent
        try:
            record = json.loads((root / ".spectrochempy-workspace.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise ValueError("Open JupyterLab from a configured SpectroChemPy workspace to use this panel") from None
        if not isinstance(record, dict) or record.get("kind") != "spectrochempy-workspace-prototype-v1" or record.get("status") != "ready" or record.get("root") != str(root) or self.workspace != root / "workspace":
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
        return {"studies": studies, "skipped": skipped, "spectrochempy": version, "platform": os.name}

    def create(self, values):
        self._root()
        if not isinstance(values, dict) or set(values) - {"title", "language", "data_dir", "link_data"}:
            raise ValueError("Provide a study title, language and optional data folder")
        if not isinstance(values.get("title"), str) or not isinstance(values.get("language", "en"), str) or values.get("language", "en") not in {"en", "fr"}:
            raise ValueError("Provide a title and an English or French document language")
        if not isinstance(values.get("link_data", True), bool) or (values.get("data_dir") is not None and not isinstance(values["data_dir"], str)):
            raise ValueError("Invalid data folder options")
        if values.get("data_dir") and not Path(values["data_dir"]).is_absolute():
            raise ValueError("Use an absolute data folder path, or leave the field empty")
        packages = [{"name": dist.name, "version": dist.version} for dist in metadata.distributions()]
        folder = create_study_files(self.workspace, values["title"], packages, language=values.get("language", "en"),
                                    data_dir=values.get("data_dir") or None, link_data=values.get("link_data", True))
        return self._item(folder)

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
