"""Reference guides stay immutable; study adaptations and prerequisites are explicit."""

import json
from types import SimpleNamespace

import pytest

from scpy_installer import core
from scpy_installer import guide_service
from scpy_installer.assistant_service import StudyService
from scpy_installer.guide_service import GuideService


@pytest.fixture
def service(tmp_path, monkeypatch):
    root = tmp_path / "installation"
    root.mkdir()
    (root / "workspace").mkdir()
    (root / core.MARKER).write_text(json.dumps({"kind": core.KIND, "id": "a" * 32, "root": str(root), "status": "ready"}))
    monkeypatch.setattr("scpy_installer.assistant_service.metadata.distributions", lambda: [SimpleNamespace(name="spectrochempy", version="1.4.0")])

    def version(name):
        if name == "spectrochempy":
            return "1.4.0"
        raise guide_service.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(guide_service.metadata, "version", version)
    studies = StudyService(root / "workspace")
    studies.create({"title": "My study", "language": "fr"})
    return GuideService(studies)


def test_catalogue_contains_24_guides_with_honest_status_and_missing_plugin(service):
    items = service.list()["guides"]
    assert len(items) == 24
    assert all(item["status"] == "source_checked" and item["execution_status"] == "not_run" for item in items)
    assert next(item for item in items if item["id"] == "general-import")["prerequisites"]["state"] == "detected"
    assert "spectrochempy-nmr" in next(item for item in items if item["id"] == "nmr-open")["prerequisites"]["reason"]


def test_reference_and_prompt_include_shared_guidance_and_study_language(service):
    result = service.detail("general-import", "studies/my-study")
    assert "Shared workflow guidance" in result["markdown"]
    assert "../COMMON.md" not in result["markdown"]
    assert "Use French" in result["prompt"]
    assert "Variants" in result["prompt"]
    assert result["study_copy"] is None


def test_adapt_creates_editable_copy_and_provenance_without_changing_reference(service):
    original = service.detail("general-baseline")["markdown"]
    result = service.adapt("general-baseline", "studies/my-study")
    assert result["created"]
    path = service.studies.workspace / result["path"]
    assert "Study adaptation" in path.read_text()
    origin = json.loads((path.parent / "source.json").read_text())
    assert origin["guide_id"] == "general-baseline" and origin["execution_status"] == "not_run"
    assert len(origin["reference_sha256"]) == 64
    assert (path.parent / "COMMON.md").is_file()
    assert service.detail("general-baseline")["markdown"] == original


def test_readapting_preserves_user_edits_and_request_uses_the_copy(service):
    item = service.adapt("general-import", "studies/my-study")
    path = service.studies.workspace / item["path"]
    path.write_text("My own scientific choices")
    again = service.adapt("general-import", "studies/my-study")
    assert not again["created"] and path.read_text() == "My own scientific choices"
    detail = service.detail("general-import", "studies/my-study")
    assert item["path"] in detail["prompt"]
    assert "My edits are the starting point" in detail["prompt"]
    assert "Use French" in detail["prompt"]


@pytest.mark.parametrize("name", ["../outside", "/absolute", "studies/../my-study", "studies/../../outside", "studies\\my-study"])
def test_adaptation_cannot_escape_the_selected_study(service, name):
    with pytest.raises((ValueError, FileNotFoundError)):
        service.adapt("general-import", name)


@pytest.mark.parametrize("identifier", ["../catalog", "unknown", "__class__", "/absolute"])
def test_unknown_or_unsafe_guide_ids_are_refused(service, identifier):
    with pytest.raises(ValueError):
        service.detail(identifier)


def test_user_guide_folder_link_cannot_redirect_writes(service, tmp_path):
    folder = service.studies.workspace / "studies/my-study"
    (folder / "guides").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError, match="stay inside"):
        service.adapt("general-import", "studies/my-study")
    assert not (tmp_path / "general-import").exists()


def test_preexisting_unrecognized_folder_is_never_overwritten(service):
    folder = service.studies.workspace / "studies/my-study/guides/general-import"
    folder.mkdir(parents=True)
    (folder / "mine.md").write_text("unique")
    with pytest.raises(ValueError, match="already exists"):
        service.adapt("general-import", "studies/my-study")
    assert (folder / "mine.md").read_text() == "unique"


def test_present_plugin_capabilities_are_checked_without_calling_them(service, monkeypatch):
    monkeypatch.setattr(guide_service.metadata, "version", lambda name: "1.4.0")
    fake = SimpleNamespace(__version__="1.4.0", nmr=SimpleNamespace(read=lambda: pytest.fail("Do not compute")))
    monkeypatch.setattr(guide_service.importlib, "import_module", lambda name: fake)
    result = service.detail("nmr-open")["prerequisites"]
    assert result["state"] == "detected"
    assert service.detail("nmr-fid1d")["prerequisites"]["state"] == "missing"


def test_import_failure_is_not_presented_as_compatibility(service, monkeypatch):
    monkeypatch.setattr(guide_service.metadata, "version", lambda name: "1.4.0")
    monkeypatch.setattr(guide_service.importlib, "import_module", lambda name: (_ for _ in ()).throw(ImportError("bad plugin")))
    assert service.detail("nmr-open")["prerequisites"]["state"] == "unchecked"


def test_unsafe_capability_text_is_not_evaluated_or_imported(service, monkeypatch):
    monkeypatch.setattr(guide_service.metadata, "version", lambda name: "1.4.0")
    monkeypatch.setattr(guide_service.importlib, "import_module", lambda name: pytest.fail("Unsafe path must not be evaluated"))
    result = guide_service.prerequisites({"requirements": {"plugin_distribution": "spectrochempy-nmr", "capabilities": ["scp.nmr.__class__"]}})
    assert result["state"] == "unchecked"


def test_linked_common_policy_in_existing_copy_is_not_accepted(service, tmp_path):
    item = service.adapt("general-import", "studies/my-study")
    common = (service.studies.workspace / item["path"]).parent / "COMMON.md"
    common.unlink()
    common.symlink_to(tmp_path / "outside.md")
    with pytest.raises(ValueError, match="not a recognized copy"):
        service.detail("general-import", "studies/my-study")
