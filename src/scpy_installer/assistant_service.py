"""Authenticated study endpoints, sharing the installer's study file engine."""

import asyncio
import builtins
import json
import keyword
import os
import re
from importlib import metadata
from pathlib import Path

from jupyter_server.auth.decorator import authorized
from jupyter_server.base.handlers import APIHandler
from tornado import web

from .desktop_examples import add_demo_material
from .study_decisions import project_token
from .study_decisions import save_decision
from .study_files import KIND
from .study_files import create_study_files
from .study_files import study_documents
from .study_variants import code_variants


class StudyService:
    def __init__(self, workspace):
        self.workspace = Path(workspace).resolve()
        self.creating = False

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
        project = record.get("project")
        try:
            # Python accepts non-finite numbers that break the entire browser inventory.
            json.dumps(project, allow_nan=False)
        except (ValueError, RecursionError):
            project = {}  # Invalid and read-only, distinct from an absent project.
        return {"folder": prefix, "study_id": record.get("id"), "project": project, "project_token": project_token(project),
                "title": record["title"], "language": record.get("language", "en"),
                "notebook": prefix + "/" + documents["notebook"], "notes": prefix + "/" + documents["notes"],
                "data": prefix + "/data" if mode != "external-path" else None,
                "data_mode": mode, "data_available": (folder / "data").is_dir() if mode != "external-path" else None}

    def trash(self, values):
        """Move this exact study directory as a unit. Never recursively unlink files."""
        from send2trash import send2trash

        if not isinstance(values, dict) or not isinstance(values.get("study"), str) or not re.fullmatch(
                r"studies/[a-zA-Z0-9][a-zA-Z0-9._-]*", values["study"]):
            raise ValueError("Invalid study.")
        folder = self._root() / values["study"]
        if (folder.resolve(strict=True) != folder or (folder / "study.json").is_symlink()
                or os.path.ismount(folder)):
            raise ValueError("Check the study path.")
        item = self._item(folder)
        if (not item["study_id"] or item["study_id"] != values.get("study_id")
                or item["title"] != values.get("confirm") or item["folder"] != values["study"]):
            raise ValueError("Study changed. Refresh and check its name.")
        if (folder / ".project-writing").exists():
            raise ValueError("Project save in progress. Try again.")
        if os.name == "nt" and str(folder).startswith("\\\\"):
            raise ValueError("Cannot move a network study to the Recycle Bin.")
        send2trash(str(folder))
        return {"removed": item["folder"]}

    def default_data_dir(self):
        """Use the scientific environment's public preference, without changing it."""
        # A running server may have imported SCP before Desktop saved a new
        # default. Prefer the validated, persisted setting in this workspace.
        config = os.environ.get("SCP_CONFIG_HOME")
        if config and Path(config).resolve() == (self.workspace.parent / "config/spectrochempy").resolve():
            path = Path(config) / "GeneralPreferences.json"
            if not path.is_symlink() and path.is_file():
                try:
                    value = json.loads(path.read_text(encoding="utf-8"))["GeneralPreferences"]["datadir"]
                    if isinstance(value, str) and Path(value).is_absolute():
                        return value
                except (KeyError, OSError, TypeError, ValueError):
                    pass
        try:
            import spectrochempy as scp
            return str(scp.preferences.datadir)
        except (ImportError, AttributeError, OSError):
            return None

    def list(self, *, include_data_dir=True):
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
        return {"studies": studies, "skipped": skipped, "spectrochempy": version, "platform": os.name,
                "default_data_dir": self.default_data_dir() if include_data_dir else None, "workspace_path": str(self.workspace), "nmr": nmr}

    def create(self, values):
        self._root()
        if not isinstance(values, dict) or set(values) - {"title", "language", "data_dir", "link_data", "demo", "gallery"}:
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
        starter = add_demo_material if demo else None
        if "gallery" in values:
            from .desktop_examples import downloaded_gallery_starter
            from .gallery_catalog import download
            if demo or values.get("data_dir"):
                raise ValueError("Gallery studies use a separate data folder.")
            starter = downloaded_gallery_starter(download(values["gallery"]))
        packages = [{"name": dist.name, "version": dist.version} for dist in metadata.distributions()]
        folder = create_study_files(self.workspace, values["title"], packages, language=values.get("language", "en"),
                                    data_dir=values.get("data_dir") or None, link_data=values.get("link_data", True),
                                    starter=starter)
        return self._item(folder)

    def _data_entries(self, values):
        """List names within one explicit data root, without opening files."""
        study = values.get("study")
        offset = values.get("offset", 0)
        if not isinstance(offset, int) or offset < 0:
            raise ValueError("Invalid data offset")
        parts = values.get("parts")
        if (not isinstance(study, str) or not re.fullmatch(r"studies/[A-Za-z0-9][A-Za-z0-9._-]*", study)
                or not isinstance(parts, list) or not all(isinstance(part, str) and part
                    and not part.startswith(".") and Path(part).name == part for part in parts)):
            raise ValueError("Invalid data location")
        folder = self.workspace / study
        item = self._item(folder)
        if values["location"] == "default":
            default = self.default_data_dir()
            if not default or not Path(default).is_absolute():
                raise ValueError("No default data directory")
            root = Path(default)
        elif values["location"] == "study":
            if item["data"]:
                root = folder / "data"
            else:
                config = folder / "config.local.json"
                if config.is_symlink():
                    raise ValueError("Check the study data configuration")
                mapping = json.loads(config.read_text(encoding="utf-8"))
                if not isinstance(mapping, dict) or not isinstance(mapping.get("data_dir"), str):
                    raise ValueError("Missing data mapping")
                root = folder / mapping["data_dir"]
        else:
            raise ValueError("Choose study or default data")
        root = root.resolve(strict=True)
        path = root.joinpath(*parts).resolve(strict=True)
        if not path.is_relative_to(root):
            raise ValueError("Choose a folder inside the data directory")
        entries = []
        for child in path.iterdir():
            if child.name.startswith(".") or child.is_symlink():
                continue
            directory = child.is_dir()
            if directory or child.is_file():
                entries.append({"name": child.name, "directory": directory})
        entries.sort(key=lambda row: (not row["directory"], row["name"].casefold()))
        return {"path": str(path), "entries": entries[offset:offset + 1000], "truncated": len(entries) > offset + 1000}

    def directories(self, values):
        """Browse server-side names only, without reading measurement files."""
        self._root()
        if isinstance(values, dict) and "location" in values:
            return self._data_entries(values)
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

    def workflow_cell(self, values):
        """Preview a single import-workflow cell without running it or editing a notebook."""
        self._root()
        study = values.get("study")
        if not isinstance(study, str) or not re.fullmatch(r"studies/[A-Za-z0-9][A-Za-z0-9._-]*", study):
            raise ValueError("Choose a study first")
        folder = self.workspace / study
        item = self._item(folder)
        if not item["study_id"] or item["study_id"] != values.get("study_id"):
            raise ValueError("The study changed. Refresh the panel first.")
        name = values.get("variable")
        if (not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,62}", name)
                or keyword.iskeyword(name) or name in vars(builtins)
                or name in {"scp", "json", "local", "handle", "selected_data_path"}):
            raise ValueError("Choose a Python variable such as X or spectra")
        step = values.get("recipe")
        if step == "step-0":
            plan = self.selected_data({k: values.get(k) for k in ("study", "source", "path")}, output=name)
            reader = values.get("reader", "auto")
            if reader in ("fid", "ser"):
                option = next((o for o in plan["options"] if o["id"] == reader), None)
                if not option:
                    raise ValueError("Choose a Bruker acquisition with acqus and install the NMR plugin")
                code = option["code"]
            else:
                if plan["kind"] != "file":
                    raise ValueError("Choose a single file or select the appropriate Bruker reader")
                suffix = Path(plan["path"]).suffix.lower()
                if reader == "auto":
                    method = "load" if suffix == ".scp" else "read"
                elif reader == "omnic" and suffix in {".spa", ".spg", ".srs"}:
                    method = "read_omnic"
                elif reader == "jcamp" and suffix in {".jdx", ".dx"}:
                    method = "read_jcamp"
                else:
                    raise ValueError("Choose a reader matching the file or use automatic detection")
                code = "import spectrochempy as scp\n\n"
                if plan["relative_file"] is not None:
                    argument = repr(plan["relative_file"])
                else:
                    code += plan["path_code"] + "\n"
                    argument = "selected_data_path"
                code += f"{name} = scp.{method}({argument})\n{name}"
        elif step == "step-1":
            code = name  # Let Jupyter render the rich NDDataset representation.
        elif step == "step-2":
            code = f"_ = {name}.plot()"
        elif step == "step-3":
            filename = values.get("filename")
            if not isinstance(filename, str) or not re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,95}\.scp", filename):
                raise ValueError("Choose a filename such as spectra.scp without a directory")
            destination = folder / "results" / filename
            if destination.parent.is_symlink() or not destination.parent.is_dir():
                raise ValueError("Check the study results folder first")
            if destination.exists() or destination.is_symlink():
                raise ValueError("A result already uses this name. Choose another filename.")
            # Native writes update the dataset name and filename. Keep the
            # original bound to its source and let SCP check for existing files.
            code = f'scp.write({name}.copy(), "results/{filename}", overwrite=False)'
        else:
            raise ValueError("Choose an import workflow step")
        return {"study_id": item["study_id"], "notebook": item["notebook"], "code": code}

    def selected_data(self, values, *, output="selected_spectrum"):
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
        relative_file = None
        if resolved.is_relative_to(data_root):
            suffix = resolved.relative_to(data_root).as_posix()
            if config["data_dir"] == "data":
                relative_file = "data/" + suffix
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
                            "code": "import spectrochempy as scp\n\n" + code + f'\n{output} = scp.nmr.read(\n    selected_data_path, protocol="topspin",\n    remove_digital_filter=False, remove_dc_offset=False,\n)\n{output}'})
        return {"study": study, "notebook": item["notebook"], "path": supplied,
                "kind": "folder" if resolved.is_dir() else "file", "relative_file": relative_file, "path_code": path_code, "markdown": note, "options": options}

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
            # Panel startup only needs the inventory. Older clients still
            # receive the data folder unless they opt out explicitly.
            include_data_dir = self.get_query_argument("data_dir", "1") != "0"
            result = await asyncio.to_thread(self.settings["scpy_study_service"].list, include_data_dir=include_data_dir)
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


class AssistantSelectedDataHandler(APIHandler):
    @web.authenticated
    @authorized(action="read", resource="contents")
    async def post(self):
        try:
            values = self.get_json_body()
            service = self.settings["scpy_study_service"]
            action = service.workflow_cell if isinstance(values, dict) and "recipe" in values else service.selected_data
            result = await asyncio.to_thread(action, values)
        except (OSError, ValueError, TypeError) as exc:
            raise web.HTTPError(400, f"Cannot use selected data: {exc}") from exc
        self.finish(result)

class AssistantDecisionHandler(APIHandler):
    @web.authenticated
    @authorized(action="write", resource="contents")
    async def post(self):
        service = self.settings["scpy_study_service"]
        try:
            result = await asyncio.to_thread(save_decision, service._root(), self.get_json_body())
        except ValueError as exc:
            raise web.HTTPError(400, str(exc)) from exc
        except (OSError, KeyError, TypeError, AttributeError) as exc:
            raise web.HTTPError(400, "Check the study record and write permissions.") from exc
        self.finish(result)


class AssistantTrashHandler(APIHandler):
    @web.authenticated
    @authorized(action="write", resource="contents")
    async def post(self):
        try:
            result = await asyncio.to_thread(self.settings["scpy_study_service"].trash, self.get_json_body())
        except ValueError as exc:
            raise web.HTTPError(400, str(exc)) from exc
        except (OSError, ImportError) as exc:
            raise web.HTTPError(400, "Could not move the study to Trash. Check the folder and permissions.") from exc
        self.finish(result)


class AssistantVariantHandler(APIHandler):
    @web.authenticated
    @authorized(action="read", resource="contents")
    @authorized(action="write", resource="contents")
    async def post(self):
        service = self.settings["scpy_study_service"]
        try:
            result = await asyncio.to_thread(code_variants, service._root(), self.get_json_body())
        except ValueError as exc:
            raise web.HTTPError(400, str(exc)) from exc
        except (OSError, KeyError, TypeError, AttributeError) as exc:
            raise web.HTTPError(400, "Check the study record and write permissions.") from exc
        self.set_header("Cache-Control", "no-store")
        self.finish(result)


class AssistantAnalysisHandler(APIHandler):
    @web.authenticated
    @authorized(action="read", resource="contents")
    async def post(self):
        from .notebook_analysis import analyze, organize_cell, organize_notebook

        try:
            payload = self.get_json_body()
            if isinstance(payload, dict) and set(payload) == {"organize"}:
                result = await asyncio.to_thread(organize_cell, payload["organize"])
            elif isinstance(payload, dict) and set(payload) == {"organize_notebook"}:
                result = await asyncio.to_thread(organize_notebook, payload["organize_notebook"])
            else:
                result = await asyncio.to_thread(analyze, payload)
        except ValueError:
            raise web.HTTPError(400, "Unsupported notebook size or format.") from None
        self.finish(result)


class AssistantGalleryHandler(APIHandler):
    @web.authenticated
    @authorized(action="read", resource="contents")
    async def get(self):
        from .gallery_catalog import catalogue

        try:
            self.finish(await asyncio.to_thread(catalogue))
        except ValueError as exc:
            raise web.HTTPError(502, str(exc)) from exc
