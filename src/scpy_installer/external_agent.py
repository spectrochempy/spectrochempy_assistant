"""Read the saved context of a verified study."""

import json

from scpy_installer.active_context import ActiveContextService
from scpy_installer.assistant_service import StudyService
from scpy_installer.guide_service import GuideService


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

    def snapshot(self):
        target = self.notebook_target()
        saved = self.context.describe_saved_context(self.study)
        if self.notebook_target() != target:
            raise ValueError("This study changed while reading its context.")
        return {
            "schema_version": 1,
            **target,
            "selected_source": saved["selected_dataset"],
            "nmr_target": saved["nmr_target"],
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
                "steps are reference context for this study. Verify the source before acting, "
                "preserve raw measurements, and ask if the intended input is ambiguous. "
                "Saved context does not establish which objects are loaded or authorize notebook "
                "changes. For an explanation, answer without editing or running cells."
            ),
        }
