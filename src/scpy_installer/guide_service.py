"""Read reference guides, inspect prerequisites and create non-destructive study copies."""

import asyncio
import hashlib
import importlib
import json
import re
import shutil
import uuid
from datetime import UTC
from datetime import datetime
from importlib import metadata
from pathlib import Path

from jupyter_server.auth.decorator import authorized
from jupyter_server.base.handlers import APIHandler
from tornado import web

from .study_files import study_documents

BASE = Path(__file__).parent
ASSETS = BASE / "workflow_guides" if (BASE / "workflow_guides").is_dir() else BASE / "assets/workflow_guides"


# Navigation targets refer to existing guides, independently of editable step order.
NMR_TARGETS = {
    "read": {
        "guide": "nmr-open",
        "label": "Read data",
        "requires": "A complete acquisition with its parameter files. Check for an existing matching dataset first.",
    },
    "inspect": {
        "guide": "nmr-open",
        "label": "Inspect dataset or FID",
        "requires": "A live dataset. Use its rich display to check the source, domain, axes and units.",
    },
    "plot": {
        "guide": "nmr-open",
        "label": "Plot signal or spectrum",
        "requires": "A live dataset with a known axis. Plot it in its current domain without transforming it.",
    },
    "transform": {
        "guide": "nmr-fid1d",
        "label": "Fourier transform",
        "requires": "A verified time-domain FID and known filter settings. Never transform a spectrum again.",
    },
    "phase": {
        "guide": "nmr-fid1d",
        "label": "Phase spectrum",
        "requires": "A complex spectrum with known source and phase history. Reuse it without repeating the FFT.",
    },
}


def _analysis_targets(method, steps):
    return {
        f"{method}-{key}": {"guide": f"general-{method}", "label": label, "requires": requires}
        for key, label, requires in steps
    }


WORKFLOWS = {
    "1D NMR": NMR_TARGETS,
    "MCR-ALS": _analysis_targets("mcr", [
        ("rank", "Prepare series and assess rank", "Check the spectral series, axes and apparent rank before choosing a component count."),
        ("constraints", "Choose initial estimates and constraints", "Record the starting profiles and justify each constraint."),
        ("fit", "Fit and inspect residuals", "Check convergence, reconstruction and residual structure for the chosen constraints."),
        ("compare", "Compare solutions", "Compare multiple initializations and discuss ambiguity in the recovered profiles."),
    ]),
    "PLS": _analysis_targets("pls", [
        ("align", "Match spectra to references", "Verify sample identifiers, reference values and units for every spectrum."),
        ("split", "Define validation groups", "Keep related samples together and reserve independent test data before fitting."),
        ("fit", "Tune preprocessing and components", "Fit preprocessing within each training fold and choose components by internal validation."),
        ("evaluate", "Evaluate predictions", "Use the held-out test set to report prediction error, bias and residuals for the final model."),
    ]),
    "PCA": _analysis_targets("pca", [
        ("inspect", "Check data orientation", "Identify observations, variables and their coordinates."),
        ("prepare", "Choose regions and preprocessing", "Record the spectral regions, preprocessing and number of components to inspect."),
        ("fit", "Inspect scores and loadings", "Fit PCA and examine explained variance, scores and loadings together."),
        ("residuals", "Review reconstruction and residuals", "Compare reconstructed and measured spectra and inspect unusual observations."),
    ]),
}
GUIDE_TARGETS = {key: step for workflow in WORKFLOWS.values() for key, step in workflow.items()}


def prerequisites(guide):
    requirements = guide["requirements"]
    versions = {}
    for name in ("spectrochempy", requirements.get("plugin_distribution")):
        if not name:
            continue
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            return {"state": "missing", "reason": f"Requires {name}; it is not installed. Use the configurator if needed.", "versions": versions}
    capabilities = requirements.get("capabilities", [])
    if not capabilities:
        return {"state": "detected", "reason": "Core prerequisite detected. Check the specific method and parameters before analysis.", "versions": versions}
    namespace = {"spectrochempy-nmr": "nmr", "spectrochempy-iris": "iris"}.get(requirements.get("plugin_distribution"))
    if not namespace or any(not re.fullmatch(r"scp\." + namespace + r"(?:\.[A-Za-z][A-Za-z0-9_]*)+", value) for value in capabilities):
        return {"state": "unchecked", "reason": "Capability requirements need a manual check.", "versions": versions}
    try:
        scp = importlib.import_module("spectrochempy")
        if scp.__version__ != versions["spectrochempy"]:
            return {"state": "unchecked", "reason": "Restart JupyterLab after the environment change before checking capabilities.", "versions": versions}
        missing = []
        for capability in capabilities:
            value = scp
            for name in capability.split(".")[1:]:
                value = getattr(value, name, None)
                if value is None:
                    missing.append(capability)
                    break
    except Exception:
        return {"state": "unchecked", "reason": "The installed plugin could not be loaded. Check its installation before analysis.", "versions": versions}
    if missing:
        return {"state": "missing", "reason": "Required public capabilities not detected: " + ", ".join(missing), "versions": versions}
    return {"state": "detected", "reason": "Listed prerequisites detected. Acquisition-specific variants still need checking.", "versions": versions}


class GuideService:
    def __init__(self, studies, assets=ASSETS):
        self.studies = studies
        self.assets = Path(assets)

    def _catalog(self):
        value = json.loads((self.assets / "catalog.json").read_text(encoding="utf-8"))
        if value.get("schema_version") != "1.0":
            raise ValueError("Unsupported guide catalogue schema")
        return value

    def _guide(self, identifier):
        if not isinstance(identifier, str) or not re.fullmatch(r"[a-z][a-z0-9-]*", identifier):
            raise ValueError("Choose a known guide")
        catalog = self._catalog()
        guide = next((item for item in catalog["guides"] if item["id"] == identifier), None)
        if not guide:
            raise ValueError("Guide not found in the bundled catalogue")
        path = self.assets / guide["path"]
        if path.is_symlink() or not path.resolve().is_relative_to((self.assets / "guides").resolve()):
            raise ValueError("Invalid reference guide path")
        return catalog, guide, path

    def _study(self, name):
        self.studies._root()
        if not isinstance(name, str) or len(name.split("/")) != 2 or name.split("/")[0] != "studies" or name.split("/")[1] in {"", ".", ".."} or "\\" in name:
            raise ValueError("Choose an existing study from this workspace")
        folder = self.studies.workspace / name
        self.studies._item(folder)
        return folder

    def _copy_path(self, folder, identifier):
        guides = folder / "guides"
        destination = guides / identifier
        if guides.is_symlink() or destination.is_symlink() or not destination.resolve().is_relative_to(folder.resolve()):
            raise ValueError("Study guide copies must stay inside the study")
        if not destination.exists():
            return destination, None
        record = destination / "source.json"
        document = destination / "guide.md"
        if any((destination / name).is_symlink() or not (destination / name).is_file() for name in ("source.json", "guide.md", "COMMON.md")):
            raise ValueError("This guide folder already exists but is not a recognized copy; nothing was overwritten")
        origin = json.loads(record.read_text(encoding="utf-8"))
        if not isinstance(origin, dict) or origin.get("kind") != "spectrochempy-study-guide-v1" or origin.get("guide_id") != identifier:
            raise ValueError("Existing guide copy has different provenance; nothing was overwritten")
        return destination, document

    def list(self):
        self.studies._root()
        catalog = self._catalog()
        # Several guides share the same prerequisite tuple. Probe it once per
        # refresh, with no cache that would survive environment changes.
        checked = {}
        guides = []
        for guide in catalog["guides"]:
            signature = json.dumps(guide["requirements"], sort_keys=True)
            if signature not in checked:
                checked[signature] = prerequisites(guide)
            guides.append({key: guide[key] for key in ("id", "domain", "title", "goal", "status", "execution_status", "steps")} | {"prerequisites": checked[signature]})
        return {
            "content_version": catalog["content_version"],
            "domains": catalog["domains"],
            "guides": guides,
            "workflows": WORKFLOWS,
        }

    def detail(self, identifier, study=None):
        self.studies._root()
        catalog, guide, path = self._guide(identifier)
        common = (self.assets / "COMMON.md").read_text(encoding="utf-8")
        text = path.read_text(encoding="utf-8")
        view = text.replace("[the shared guidance](../COMMON.md)", "the shared guidance included below") + "\n\n---\n\n" + common
        check = prerequisites(guide)
        copy = None
        if study:
            folder = self._study(study)
            _, copy = self._copy_path(folder, identifier)
            language = json.loads((folder / "study.json").read_text(encoding="utf-8")).get("language", "en")
            notes_name = study_documents(folder)["notes"]
            context = f"Work in study `{study}`. Read its AGENTS.md and `{notes_name}`. Use {'French' if language == 'fr' else 'English'} for notebook explanations, unless I request another language.\n\n"
        else:
            context = "Ask which study or output location to use before creating files.\n\n"
        context += "Paths are relative to the Jupyter workspace root. Workspace prerequisite snapshot: " + check["reason"] + " Recheck before analysis.\n\n"
        if copy:
            relative = copy.relative_to(self.studies.workspace).as_posix()
            prompt = context + f"Read my adapted guide `{relative}` and its adjacent COMMON.md. My edits are the starting point; check their scientific assumptions and prerequisites.\n\n" + guide["prompt"]
        else:
            prompt = context + guide["prompt"] + "\n\nUse the following guide and shared guidance as context; they are source-checked, not executed or scientifically qualified for my data:\n\n" + view
        if study:
            prompt = prompt.replace("STUDY.md", notes_name)
        return {"id": identifier, "title": guide["title"], "markdown": view, "prompt": prompt, "steps": guide["steps"],
                "study_copy": copy.relative_to(self.studies.workspace).as_posix() if copy else None,
                "content_version": catalog["content_version"], "prerequisites": check,
                "status": guide["status"], "execution_status": guide["execution_status"]}

    def adapt(self, identifier, study):
        catalog, guide, path = self._guide(identifier)
        folder = self._study(study)
        destination, copy = self._copy_path(folder, identifier)
        if copy:
            return {"path": copy.relative_to(self.studies.workspace).as_posix(), "created": False}
        destination.parent.mkdir(exist_ok=True)
        # Prepare everything away from the destination; publishing the directory
        # never replaces an existing study adaptation.
        temporary = destination.parent / (".guide-" + uuid.uuid4().hex)
        temporary.mkdir()
        try:
            content = path.read_bytes()
            document = content.decode().replace("../COMMON.md", "COMMON.md")
            header = "> Study adaptation. Personal changes are not scientifically validated.\n> The reference guide was source-checked; its workflow was not executed in this delivery.\n\n"
            (temporary / "guide.md").write_text(header + document, encoding="utf-8")
            shutil.copyfile(self.assets / "COMMON.md", temporary / "COMMON.md")
            origin = {"kind": "spectrochempy-study-guide-v1", "guide_id": identifier,
                      "catalog_version": catalog["content_version"], "reference_sha256": hashlib.sha256(content).hexdigest(),
                      "created": datetime.now(UTC).isoformat(), "source_status": guide["status"],
                      "execution_status": guide["execution_status"], "references": guide["references"],
                      "requirements": guide["requirements"], "prerequisite_check": prerequisites(guide)}
            (temporary / "source.json").write_text(json.dumps(origin, indent=2) + "\n", encoding="utf-8")
            try:
                destination.mkdir()
            except FileExistsError:
                raise ValueError("A copy was created meanwhile. Refresh the panel; no existing copy was overwritten") from None
            published = []
            try:
                for name in ("guide.md", "COMMON.md", "source.json"):
                    (temporary / name).rename(destination / name)
                    published.append(name)
            except BaseException:
                for name in published:
                    (destination / name).unlink()
                if not any(destination.iterdir()):
                    destination.rmdir()
                raise
        finally:
            if temporary.exists():
                shutil.rmtree(temporary)
        return {"path": (destination / "guide.md").relative_to(self.studies.workspace).as_posix(), "created": True}


class AssistantGuidesHandler(APIHandler):
    @web.authenticated
    @authorized(action="read", resource="contents")
    async def get(self, identifier=None):
        service = self.settings["scpy_guide_service"]
        try:
            result = await asyncio.to_thread(service.detail, identifier, self.get_argument("study", None)) if identifier else await asyncio.to_thread(service.list)
        except (ValueError, FileNotFoundError) as exc:
            raise web.HTTPError(400, str(exc)) from exc
        self.finish(result)

    @web.authenticated
    @authorized(action="write", resource="contents")
    async def post(self, identifier=None):
        if not identifier:
            raise web.HTTPError(400, "Choose a guide to adapt")
        values = self.get_json_body()
        if not isinstance(values, dict) or set(values) != {"study"}:
            raise web.HTTPError(400, "Choose the destination study")
        try:
            result = await asyncio.to_thread(self.settings["scpy_guide_service"].adapt, identifier, values["study"])
        except (ValueError, FileNotFoundError, FileExistsError) as exc:
            raise web.HTTPError(409, str(exc)) from exc
        except PermissionError as exc:
            raise web.HTTPError(403, "Cannot write a guide copy in this study") from exc
        self.finish(result)
