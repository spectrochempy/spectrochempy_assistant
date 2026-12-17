"""Read the saved context of a verified study."""

import hashlib
import json
import os
import stat
from datetime import UTC, datetime
from pathlib import Path

from .active_context import ActiveContextService, encode_saved_context
from .assistant_service import StudyService
from .guide_service import GuideService
from .project_evidence import project_summary, read_project_record


class NotesTooLargeError(ValueError):
    """The notes exceed the local MCP read limit."""


class StudyContext:
    def __init__(self, workspace, study, identity=None):
        self.guides = GuideService(StudyService(workspace))
        self.study = study
        self.folder = self.guides._study(study)
        self.identity = self._identity()
        if identity is not None and self.identity != identity:
            raise ValueError("This study has changed. Open a new agent session for it.")
        self.context = ActiveContextService(self.guides)

    def _identity(self):
        folder = self.guides._study(self.study)
        self.guides.studies._item(folder)
        identity = json.loads((folder / "study.json").read_text(encoding="utf-8")).get("id")
        if not isinstance(identity, str) or not identity:
            raise ValueError("The study has no saved identity.")
        return identity

    def notebook_target(self):
        item = self.guides.studies._item(self.folder)
        if self._identity() != self.identity:
            raise ValueError("This study has changed. Reopen it from the agent.")
        return {"study": self.study, "study_id": self.identity, "notebook": item["notebook"],
                "notes": item["notes"], "language": item["language"]}

    def scientific_file_versions(self, include_notes):
        folder, context = self.context._context_path(self.study)
        paths = [folder / "study.json", context]
        if include_notes:
            paths.append(folder / Path(self.notebook_target()["notes"]).name)
        versions = []
        for path in paths:
            try:
                status = path.lstat()
            except FileNotFoundError:
                versions.append(None)
            else:
                versions.append((status.st_dev, status.st_ino, status.st_size, status.st_mtime_ns, status.st_ctime_ns))
        return versions

    def run_history(self, request):
        from .study_variants import read_run_history

        target = self.notebook_target()
        result = read_run_history(self.guides.studies._root(), target, request)
        if self.notebook_target() != target:
            raise ValueError("Study changed. Reopen it before reading run history.")
        return {**target, **result}

    def _project_index(self):
        if (self.folder / "study.json").is_symlink():
            raise ValueError("Invalid study metadata path.")
        item = self.guides.studies._item(self.folder)
        if item["study_id"] != self.identity:
            raise ValueError("This study has changed. Reopen it from the agent.")
        return item["project"], item["project_token"]

    def project_evidence(self, request):
        versions = self.scientific_file_versions(False)
        target = self.notebook_target()
        result = read_project_record(*self._project_index(), request)
        if self.notebook_target() != target or self.scientific_file_versions(False) != versions:
            raise ValueError("This study changed while reading Project evidence.")
        return {**target, **result}

    def preview_workflow(self, expected, guides):
        """Validate a proposed workflow with the same service as the panel."""
        if type(expected) is not int or expected < 0:
            raise ValueError("Provide the context revision returned by get_study_context.")
        target = self.notebook_target()
        saved = self.context.read_saved(self.study)
        if expected != saved["revision"]:
            return {**target, "status": "revision_conflict", "context_revision": saved["revision"]}
        proposed = self.context.assemble(self.study, {
            **target, "guides": guides, "selected_dataset": saved["selected_dataset"],
        })["guides"]
        projected = []
        for requested, guide in zip(guides, proposed, strict=True):
            for key in ("instance", "target"):
                if requested.get(key) != guide.get(key):
                    raise ValueError("This panel version cannot represent the proposed guide occurrence or focus.")
            projected.append({
                key: guide[key] for key in ("id", "instance", "title", "steps", "target", "target_details", "progress", "cell_links")
                if key in guide
            })
        fields = self.context._persistent(self.study, {**saved, "guides": guides})
        encode_saved_context({
            "schema_version": 1, "study_id": target["study_id"], "revision": expected + 1,
            "writer": "0" * 36, "sequence": 2**53 - 1,
            **fields,
        })
        current = self.context.read_saved(self.study)
        if self.notebook_target() != target:
            raise ValueError("This study changed while preparing the proposal.")
        if current["revision"] != expected:
            return {**target, "status": "revision_conflict", "context_revision": current["revision"]}
        return {**target, "status": "preview", "context_revision": expected,
                "before": saved["guides"], "after": projected}

    def read_notes(self, offset):
        if type(offset) is not int or offset < 0:
            raise ValueError("Choose a non-negative notes offset.")
        target = self.notebook_target()
        path = self.folder / Path(target["notes"]).name
        limit = 1024 * 1024
        try:
            descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
            with os.fdopen(descriptor, "rb") as stream:
                opened = os.fstat(stream.fileno())
                if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(opened, path.lstat()):
                    raise ValueError("The study notes are not a regular file.")
                if opened.st_size > limit:
                    raise NotesTooLargeError("The notes exceed the 1 MiB MCP limit. Open them in JupyterLab.")
                content = stream.read(limit + 1)
                if os.fstat(stream.fileno()).st_mtime_ns != opened.st_mtime_ns:
                    raise ValueError("The study notes changed while reading. Retry from offset zero.")
            if len(content) > limit:
                raise NotesTooLargeError("The notes exceed the 1 MiB MCP limit. Open them in JupyterLab.")
            text = content.decode("utf-8")
        except OSError:
            raise ValueError("The study notes could not be read.") from None
        if self.notebook_target() != target or not os.path.samestat(opened, path.lstat()):
            raise ValueError("The study notes changed while reading. Retry from offset zero.")
        end = offset + 8000
        return {**target, "text": text[offset:end], "offset": offset,
                "next_offset": end if end < len(text) else None,
                "notes_revision": hashlib.sha256(content).hexdigest()}

    def preview_note(self, expected, text, kind, reference):
        """Prepare an attributed note entry without copying or changing any file."""
        if (not isinstance(text, str) or not text.strip() or len(text) > 2000
                or kind not in ("step", "cell", "result") or not isinstance(reference, str)
                or not reference.strip() or len(reference) > 255 or "\n" in reference or "\r" in reference):
            raise ValueError("Provide a short note and one step, cell, or result reference.")
        notes = self.read_notes(0)
        if expected != notes["notes_revision"]:
            return {"status": "revision_conflict"}
        date = datetime.now(UTC).isoformat(timespec="seconds")
        entry = f"### {date} · Agent suggestion\n\n- Reference ({kind}): {reference.strip()}\n\n{text.strip()}"
        return {"status": "preview", "notes": notes["notes"], "notes_revision": expected, "entry": entry}

    def snapshot(self, *, include_notes_revision=False, include_project=False):
        versions = self.scientific_file_versions(include_notes_revision)
        target = self.notebook_target()
        saved = self.context.describe_saved_context(self.study)
        assembled = self.context.assemble(self.study, {
            **target,
            "guides": saved["guides"],
            "selected_dataset": saved["selected_dataset"],
        })
        workflow = []
        focus = None
        for guide in assembled["guides"]:
            key = {"id": guide["id"], "instance": guide.get("instance")}
            workflow.append({
                **key, "title": guide["title"], "requirements": guide["requirements"],
                "target": guide.get("target"),
                "steps": guide["steps"],
                **({"cell_links": guide["cell_links"]} if guide.get("cell_links") else {}),
                **({"progress": guide["progress"]} if guide.get("progress") else {}),
                "active_steps": [
                    {"index": index, "text": step["text"]}
                    for index, step in enumerate(guide["steps"]) if step["enabled"]
                ],
            })
            if guide.get("target"):
                details = guide["target_details"]
                focus = {"guide_id": key["id"], "instance": key["instance"],
                         "target": guide["target"], "label": details["label"],
                         "prerequisite": details["requires"]}

        snapshot = {
            "schema_version": 1,
            **target,
            "selected_source": saved["selected_dataset"],
            "nmr_target": saved["nmr_target"],
            "workflow": workflow,
            "methods": [
                {key: guide[key] for key in ("id", "title", "requirements", "status", "execution_status")}
                for guide in self.guides._catalog()["guides"]
            ],
            "focus": focus,
            "kernel_state": "not_inspected",
            "context_revision": saved["revision"],
            "guides": [
                {"id": guide["id"], "title": guide["title"], "steps": [
                    step["text"] for step in guide["steps"] if step["enabled"]
                ]}
                for guide in saved["guides"]
            ],
            "instructions": (
                "Use the latest user request to decide what to do. The saved source and enabled "
                "steps are reference context for this study. A focus describes the intended step, "
                "without establishing completion or authorizing its execution. Verify the source before acting, "
                "preserve raw measurements, and ask if the intended input is ambiguous. "
                "Saved context does not establish which objects are loaded or authorize notebook "
                "changes. For an explanation, answer without editing or running cells. "
                "For notebook code, prefer the installed public SpectroChemPy API (import spectrochempy "
                "as scp) where equivalent. Preserve units, coordinates and masks. For example, consider "
                "scp.Coord.linspace for evenly spaced coordinates. Explain when another library is needed."
            ),
        }
        if include_project:
            snapshot["project"] = project_summary(*self._project_index())
        if include_notes_revision:
            try:
                snapshot["notes_revision"] = self.read_notes(0)["notes_revision"]
            except NotesTooLargeError:
                snapshot.update(notes_revision="oversized", notes_omitted=True)
        if self.notebook_target() != target or self.scientific_file_versions(include_notes_revision) != versions:
            raise ValueError("This study changed while reading its context.")
        return snapshot
