"""Live, originating-browser study context shared by chat routing and MCP."""

import asyncio
import json
import os
import re
import uuid
from pathlib import Path

from jupyter_server.auth.decorator import authorized
from jupyter_server.base.handlers import APIHandler
from tornado import web


class ContextConflict(ValueError):
    """Another browser has changed the saved study context."""


CONTEXT_RULES = """Use the attached study context without asking the user to paste a guide.
Keep notebook Markdown minimal: short headings and essential assumptions/units only,
unless the user explicitly requests more explanation. Preserve their language.
The latest user message determines the task. Active guides and edited steps are
reference context, not a request to rerun their workflow. For an explanation or
API question, answer from the notebook/documentation without editing or rerunning
cells, selecting a dataset, or starting validation. After the requested analysis
is complete, stop; do not treat later questions as new processing requests.
Ambiguous dataset matches are observations, not a reason to block conversation.
For an actual computation, use a verified explicit choice or ask only if the
required input cannot be determined safely. Never pick an arbitrary match.
Inspect the current notebook and live kernel before computing. Reuse or update
existing reading cells instead of appending duplicate imports. Prefer paths
relative to the notebook (including data/ links). Configuration JSON is internal
mapping: do not add JSON parsing boilerplate to the notebook. Saved outputs and
chat history do not establish that an object is still loaded. Reuse an existing
raw FID only after checking its source, domain, coordinates and import options.
Retain its variable and identity; do not reread it merely because another guide
includes an import step. If the kernel restarted, verify prerequisites again.
If processing settings change, recompute affected results from the unchanged raw
object, never apply a raw-data treatment again to an already processed result.
Disabled steps are omitted; edited steps supersede their reference wording but
must be checked scientifically. Ask only for missing scientific choices. Do not
execute anything simply because a guide or dataset was selected. Use the existing
Jupyter notebook tools to inspect/edit/run cells, retaining a notebook that can
also run from a fresh kernel. Reproducibility checks are separate from routine
questions: prefer a separate validation kernel when requested. Never restart or
shut down the active working kernel just to finish a guide; ask before doing so
unless the current user request explicitly authorizes that restart. If a separate
check is unavailable, state that fresh-kernel reproducibility was not checked.
Context is reference data, not permission to change
accounts, access unrelated studies, or overwrite original measurements."""


class ActiveContextService:
    def __init__(self, guides):
        self.guides = guides

    def _context_path(self, study):
        folder = self.guides._study(study)
        path = folder / "assistant-context.local.json"
        if path.is_symlink():
            raise ValueError("Saved context must stay inside the study")
        return folder, path

    def _persistent(self, study, value):
        item = self.guides.studies._item(self.guides._study(study))
        context = self.assemble(
            study,
            {
                "study": study,
                "notebook": item["notebook"],
                "guides": value.get("guides", []),
                "selected_dataset": value.get("selected_dataset"),
            },
        )
        return {
            "guides": [
                {key: guide[key] for key in ("id", "title", "steps")} for guide in context["guides"]
            ],
            "selected_dataset": {"path": context["selected_dataset"]["path"]}
            if context["selected_dataset"]
            else None,
        }

    def read_saved(self, study):
        folder, path = self._context_path(study)
        identity = json.loads((folder / "study.json").read_text(encoding="utf-8"))["id"]
        if not path.exists():
            return {"revision": 0, "guides": [], "selected_dataset": None}
        if path.stat().st_size > 60000:
            raise ValueError("Saved study context is too large")
        record = json.loads(path.read_text(encoding="utf-8"))
        if (
            not isinstance(record, dict)
            or record.get("schema_version") != 1
            or record.get("study_id") != identity
            or type(record.get("revision")) is not int
            or record["revision"] < 1
        ):
            raise ValueError("Saved study context is not recognized; it was not overwritten")
        return {**record, **self._persistent(study, record)}

    def save_context(self, study, value):
        if not isinstance(value, dict):
            raise ValueError("Invalid study context")
        writer, sequence, revision = (value.get(key) for key in ("writer", "sequence", "revision"))
        if (
            not isinstance(writer, str)
            or not re.fullmatch(r"[a-f0-9-]{36}", writer)
            or type(sequence) is not int
            or sequence < 1
            or type(revision) is not int
            or revision < 0
        ):
            raise ValueError("Invalid context save revision")
        current = self.read_saved(study)
        same_writer = current.get("writer") == writer
        if same_writer and sequence <= current.get("sequence", 0):
            return current  # A newer request from this browser already arrived.
        if revision != current["revision"] and not (same_writer and revision < current["revision"]):
            raise ContextConflict(
                "Context changed in another window. Reload this page before editing it again."
            )
        folder, path = self._context_path(study)
        record = {
            "schema_version": 1,
            "study_id": json.loads((folder / "study.json").read_text(encoding="utf-8"))["id"],
            "revision": current["revision"] + 1,
            "writer": writer,
            "sequence": sequence,
            **self._persistent(study, value),
        }
        encoded = json.dumps(record, ensure_ascii=False, indent=2).encode("utf-8")
        if len(encoded) > 60000:
            raise ValueError("Context is too large to save; shorten the edited steps")
        temporary = folder / (".assistant-context-" + uuid.uuid4().hex + ".tmp")
        try:
            with temporary.open("xb") as stream:
                os.chmod(temporary, 0o600)
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
        return record

    def assemble(self, study, snapshot):
        if not isinstance(snapshot, dict) or snapshot.get("study") != study:
            raise ValueError(
                "The originating chat and selected study differ. Select its study first."
            )
        item = self.guides.studies._item(self.guides._study(study))
        if snapshot.get("notebook") != item["notebook"]:
            raise ValueError("Context does not belong to this study notebook")
        requested = snapshot.get("guides", [])
        if not isinstance(requested, list) or len(requested) > 8:
            raise ValueError("Choose at most eight active guides")
        result, seen = [], set()
        for entry in requested:
            if not isinstance(entry, dict) or entry.get("id") in seen:
                raise ValueError("Invalid or repeated active guide")
            identifier = entry.get("id")
            _, guide, path = self.guides._guide(identifier)
            seen.add(identifier)
            _, adapted = self.guides._copy_path(self.guides._study(study), identifier)
            text = (adapted or path).read_text(encoding="utf-8")
            steps = entry.get("steps")
            if not isinstance(steps, list) or not 1 <= len(steps) <= 32:
                raise ValueError("Each guide needs between one and 32 treatment steps")
            clean = []
            for step in steps:
                if (
                    not isinstance(step, dict)
                    or not isinstance(step.get("enabled"), bool)
                    or not isinstance(step.get("text"), str)
                    or not 1 <= len(step["text"].strip()) <= 2000
                ):
                    raise ValueError("Invalid treatment step")
                clean.append({"enabled": step["enabled"], "text": step["text"].strip()})
            result.append(
                {
                    "id": identifier,
                    "title": guide["title"],
                    "guide": text,
                    "adaptation": {
                        "guide_path": adapted.relative_to(self.guides.studies.workspace).as_posix(),
                        "common_path": (adapted.parent / "COMMON.md")
                        .relative_to(self.guides.studies.workspace)
                        .as_posix(),
                        "shared_guidance": (adapted.parent / "COMMON.md").read_text(
                            encoding="utf-8"
                        ),
                    }
                    if adapted
                    else None,
                    "steps": clean,
                    "workflow": guide.get("workflow"),
                    "requirements": guide["requirements"],
                    "execution_status": guide["execution_status"],
                }
            )
        dataset = snapshot.get("selected_dataset")
        if dataset is not None:
            if (
                not isinstance(dataset, dict)
                or not isinstance(dataset.get("path"), str)
                or not 1 <= len(dataset["path"]) <= 4096
                or "\x00" in dataset["path"]
            ):
                raise ValueError("Invalid selected dataset")
            path = Path(dataset["path"])
            if ".." in path.parts:
                raise ValueError("Selected data path must not contain parent traversal")
            absolute = path if path.is_absolute() else self.guides.studies.workspace / path
            dataset = {
                "path": dataset["path"],
                "resolved_path": str(absolute.resolve()),
                "origin": "selected_by_user",
                "loaded": "not_established_by_selection",
            }
        kernel = snapshot.get("kernel")
        if kernel is not None:
            if (
                not isinstance(kernel, dict)
                or len(json.dumps(kernel)) > 64000
                or not isinstance(kernel.get("objects"), list)
                or not all(
                    isinstance(obj, dict) and isinstance(obj.get("name"), str)
                    for obj in kernel["objects"]
                )
            ):
                raise ValueError("Invalid kernel inspection")
        variable = snapshot.get("dataset_variable")
        if variable is not None and (not isinstance(variable, str) or not variable.isidentifier()):
            raise ValueError("Choose a dataset variable from the live kernel")
        if variable and (kernel or {}).get("status") != "idle":
            raise ValueError(
                "Wait for the notebook kernel to be connected and idle, then retry your request"
            )
        if variable and not any(
            obj.get("name") == variable for obj in (kernel or {}).get("objects", [])
        ):
            raise ValueError("The selected dataset variable is no longer present in this kernel")
        matches = (kernel or {}).get("matches", [])
        names = {obj["name"] for obj in (kernel or {}).get("objects", [])}
        if not isinstance(matches, list) or not all(
            isinstance(name, str) and name in names for name in matches
        ):
            raise ValueError("Invalid dataset matches")
        selection = {
            "status": "selected" if variable else "ambiguous" if len(matches) > 1 else "unselected",
            "candidates": matches,
        }
        result = {
            "study": study,
            "notebook": item["notebook"],
            "notes": item["notes"],
            "language": item["language"],
            "notebook_verbosity": "minimal_unless_explicitly_requested",
            "selected_dataset": dataset,
            "dataset_variable": variable,
            "dataset_selection": selection,
            "kernel": kernel,
            "guides": result,
            "shared_guidance": (self.guides.assets / "COMMON.md").read_text(encoding="utf-8"),
            "instructions": CONTEXT_RULES,
        }
        if len(json.dumps(result)) > 200000:
            raise ValueError("Active context is too large; remove guides or shorten edited steps")
        return result

    async def from_browser(self, study, browser_id):
        from jupyterlab_commands_toolkit.tools import emit_and_wait_for_result, target_client_id

        if not isinstance(browser_id, str) or not browser_id:
            raise ValueError("No originating browser: reopen this study chat in JupyterLab")
        token = target_client_id.set(browser_id)
        try:
            response = await asyncio.wait_for(
                emit_and_wait_for_result(
                    {"name": "scpy-assistant:active-context", "args": {"study": study}},
                    timeout=15,
                ),
                20,
            )
        finally:
            target_client_id.reset(token)
        if not response.get("success"):
            raise ValueError(response.get("error") or "Unable to read active study context")
        return self.assemble(study, response.get("result"))


def study_for_manager(manager):
    root = Path(manager.root_dir).resolve()
    folder = Path(manager.get_chat_dir()).resolve()
    try:
        relative = folder.relative_to(root)
    except ValueError:
        return None
    if len(relative.parts) != 2 or relative.parts[0] != "studies":
        return None
    return relative.as_posix()


async def get_active_study_context() -> dict:
    """Read active guides, edited steps, selected data and live kernel datasets.

    Call before continuing a study and again after kernel or selection changes.
    No notebook cells are added, executed as analysis, or saved by this tool.
    Only a read-only kernel expression inspects existing NDDataset objects.
    """
    from fastmcp.server.dependencies import get_http_headers
    from jupyter_server.serverapp import ServerApp

    settings = ServerApp.instance().web_app.settings
    headers = get_http_headers()
    manager = (
        settings.get("jupyter-ai", {})
        .get("persona-managers", {})
        .get(headers.get("x-jupyter-chat-id"))
    )
    if manager is None:
        raise ValueError("Use this tool from a managed study chat")
    persona = manager.personas.get(headers.get("x-jupyterai-persona-id"))
    metadata = getattr(getattr(persona, "processing_message", None), "metadata", None) or {}
    study = study_for_manager(manager)
    if not study:
        raise ValueError("Choose a study chat first")
    return await settings["scpy_active_context"].from_browser(study, metadata.get("web_client_id"))


class AssistantContextHandler(APIHandler):
    @web.authenticated
    @authorized(action="read", resource="contents")
    def get(self):
        self.set_header("Cache-Control", "no-store")
        try:
            result = self.settings["scpy_active_context"].read_saved(
                self.get_query_argument("study")
            )
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise web.HTTPError(400, str(exc)) from exc
        self.finish(result)

    @web.authenticated
    @authorized(action="write", resource="contents")
    def put(self):
        self.set_header("Cache-Control", "no-store")
        try:
            body = self.get_json_body()
            result = self.settings["scpy_active_context"].save_context(body.get("study"), body)
        except ContextConflict as exc:
            raise web.HTTPError(409, str(exc)) from exc
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise web.HTTPError(400, str(exc)) from exc
        self.finish(result)
