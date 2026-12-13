"""A conditional notebook write at the managed Jupyter file-manager boundary."""

import asyncio
import hashlib
import inspect
import json
import re
import threading
from contextvars import ContextVar
from pathlib import Path

from jupyter_client.jsonutil import json_default
from jupyter_core.utils import ensure_async
from jupyter_server.auth.decorator import authorized
from jupyter_server.base.handlers import APIHandler
from jupyter_server.services.contents.filemanager import AsyncFileContentsManager
from jupyter_server.services.contents.filemanager import FileContentsManager
from jupyter_server.services.contents.largefilemanager import AsyncLargeFileManager
from jupyter_server.services.contents.largefilemanager import LargeFileManager
from tornado import web


def _fingerprint(path, algorithm):
    if path.is_symlink() or not path.is_file():
        raise web.HTTPError(409, "The original notebook is no longer available")
    try:
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, algorithm).hexdigest()
    except OSError as exc:
        raise web.HTTPError(409, "The original notebook is no longer available") from exc


class ConditionalNotebookSave:
    def __init__(self, manager):
        self.manager = manager
        self.request = ContextVar("assistant_notebook_save", default=None)
        write = getattr(manager, "_save_notebook", None)
        self.available = type(manager) in (FileContentsManager, AsyncFileContentsManager, LargeFileManager,
                                           AsyncLargeFileManager) and callable(write)
        if not self.available:
            return
        uploads = set()
        native_save = manager.save

        def note_chunk(path, model):
            if model.get("chunk") == 1:
                uploads.add(path)
            elif model.get("chunk") in (None, -1):
                uploads.discard(path)

        def check_upload(path):
            if self.request.get() and path in uploads:
                raise web.HTTPError(409, "A notebook file upload is still in progress")

        def clear_uploads(path):
            target = Path(manager._get_os_path(path)).resolve()
            uploads.difference_update({item for item in uploads if item == target or target in item.parents})

        def move_uploads(old_path, new_path):
            source = Path(manager._get_os_path(old_path)).resolve()
            target = Path(manager._get_os_path(new_path)).resolve()
            moved = {target / item.relative_to(source) for item in uploads
                     if item == source or source in item.parents}
            clear_uploads(old_path)
            clear_uploads(new_path)
            uploads.update(moved)

        if inspect.iscoroutinefunction(write):
            lock = asyncio.Lock()
            owner = None

            def serialize(operation, after=None):
                async def execute(*args, **kwargs):
                    result = await operation(*args, **kwargs)
                    if after:
                        after(*args, **kwargs)
                    return result

                async def run(*args, **kwargs):
                    nonlocal owner
                    caller = asyncio.current_task()
                    if owner is caller:
                        return await execute(*args, **kwargs)
                    async with lock:
                        owner = caller
                        try:
                            return await execute(*args, **kwargs)
                        finally:
                            owner = None
                return run

            async def guarded(os_path, *args, **kwargs):
                path = Path(os_path)
                attempt = self.verify(path)
                result = await write(os_path, *args, **kwargs)
                self.record(path, attempt)
                return result

            async def save_path(model, path=""):
                target = Path(manager._get_os_path(path)).resolve()
                check_upload(target)
                result = await native_save(model, path)
                note_chunk(target, model)
                return result
        else:
            lock = threading.RLock()

            def serialize(operation, after=None):
                def run(*args, **kwargs):
                    with lock:
                        result = operation(*args, **kwargs)
                        if after:
                            after(*args, **kwargs)
                        return result
                return run

            def guarded(os_path, *args, **kwargs):
                path = Path(os_path)
                attempt = self.verify(path)
                result = write(os_path, *args, **kwargs)
                self.record(path, attempt)
                return result

            def save_path(model, path=""):
                target = Path(manager._get_os_path(path)).resolve()
                check_upload(target)
                result = native_save(model, path)
                note_chunk(target, model)
                return result
        manager._save_notebook = guarded
        # The file manager handles notebook saves, text uploads and chunked
        # uploads through save(). Keep filesystem renames and deletions in the
        # same ordering, including when a whole study directory is moved.
        manager.save = serialize(save_path)
        manager.rename_file = serialize(manager.rename_file, move_uploads)
        manager.delete_file = serialize(manager.delete_file, clear_uploads)
        # Reads may recover a notebook from its temporary backup, and native
        # directory copies and checkpoints access files directly. Keep each
        # native operation whole, including its nested contents calls.
        operations = ("get", "copy", "new", "new_untitled", "rename",
                      "delete", "update", "trust_notebook", "create_checkpoint", "restore_checkpoint",
                      "delete_checkpoint", "list_checkpoints")
        for operation in operations:
            setattr(manager, operation, serialize(getattr(manager, operation)))

    def verify(self, path):
        attempt = self.request.get()
        if attempt:
            try:
                record = json.loads((path.parent / "study.json").read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise web.HTTPError(409, "The study changed") from exc
            if (path != attempt["path"] or path.resolve() != path or not isinstance(record, dict) or
                    record.get("id") != attempt["study_id"] or record.get("notebook") != path.name or
                    _fingerprint(path, attempt["algorithm"]) != attempt["expected"]):
                raise web.HTTPError(409, "The notebook changed on disk")
        return attempt

    def record(self, path, attempt):
        if attempt:
            attempt["written"] = _fingerprint(path, attempt["algorithm"])

    async def save(self, path, model, expected, algorithm, study_id):
        if not self.available:
            raise web.HTTPError(503, "This Jupyter server cannot guard notebook saves")
        if (algorithm not in ("sha256", "sha384", "sha512") or
                not isinstance(expected, str) or
                not re.fullmatch(r"[a-f0-9]+", expected) or
                len(expected) != hashlib.new(algorithm).digest_size * 2):
            raise web.HTTPError(400, "A supported notebook hash is required")
        if not isinstance(model, dict) or model.get("type") != "notebook" or not isinstance(model.get("content"), dict):
            raise web.HTTPError(400, "Expected a notebook document")
        relative = path.relative_to(Path(self.manager.root_dir)).as_posix()
        attempt = {"path": path, "algorithm": algorithm, "expected": expected, "study_id": study_id}
        token = self.request.set(attempt)
        try:
            result = await ensure_async(self.manager.save(model, relative))
        finally:
            self.request.reset(token)
        if "written" not in attempt:
            raise web.HTTPError(503, "The Jupyter file manager did not report the guarded write")
        return {**result, "hash": attempt["written"], "hash_algorithm": algorithm}


class NotebookSaveHandler(APIHandler):
    @web.authenticated
    @authorized(action="write", resource="contents")
    async def post(self):
        if not self.settings.get("page_config_data", {}).get("exposeAppInBrowser"):
            raise web.HTTPError(404)
        body = self.get_json_body()
        if not isinstance(body, dict):
            raise web.HTTPError(400, "Expected a notebook save request")
        relative = body.get("path")
        parts = relative.split("/") if isinstance(relative, str) else []
        if (len(parts) != 3 or parts[0] != "studies" or parts[1] in ("", ".", "..") or
                "\\" in parts[1] or "\0" in parts[1]):
            raise web.HTTPError(400, "Choose a study notebook")
        studies = self.settings["scpy_study_service"]
        folder = studies.workspace / "studies" / parts[1]
        try:
            item = studies._item(folder)
            identity = json.loads((folder / "study.json").read_text(encoding="utf-8")).get("id")
        except (OSError, ValueError) as exc:
            raise web.HTTPError(409, "The study changed") from exc
        if item["notebook"] != relative or not isinstance(identity, str) or identity != body.get("study_id"):
            raise web.HTTPError(409, "The study notebook changed")
        guard = self.settings["scpy_notebook_save"]
        result = await guard.save(studies.workspace / relative, body.get("model"), body.get("hash"),
                                  body.get("algorithm"), identity)
        self.finish(json.dumps(result, default=json_default))
