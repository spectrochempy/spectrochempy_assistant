"""The panel and installer share study files, without exposing arbitrary documents."""

import json
from types import SimpleNamespace

import pytest

from scpy_installer import assistant_service
from scpy_installer import core
from scpy_installer import save_bridge
from scpy_installer.assistant_service import StudyService


@pytest.fixture
def service(tmp_path, monkeypatch):
    root = tmp_path / "installation"
    root.mkdir()
    workspace = root / "workspace"
    workspace.mkdir()
    (root / core.MARKER).write_text(json.dumps({"kind": core.KIND, "id": "a" * 32, "root": str(root), "status": "ready"}))
    monkeypatch.setattr(assistant_service.metadata, "version", lambda name: "1.4.0")
    monkeypatch.setattr(assistant_service.metadata, "distributions", lambda: [SimpleNamespace(name="spectrochempy", version="1.4.0")])
    return StudyService(workspace)


def test_create_then_list_returns_relative_notebook_and_notes(service):
    item = service.create({"title": "Étude API", "language": "fr"})
    assert item["folder"] == "studies/etude-api"
    assert item["notebook"] == "studies/etude-api/analysis.ipynb"
    assert item["notes"] == "studies/etude-api/STUDY.md"
    assert service.list()["studies"] == [item]
    assert service.list()["spectrochempy"] == "1.4.0"


@pytest.mark.parametrize("value", [None, [], {"title": 123}, {"title": "x", "language": []}, {"title": "x", "link_data": "yes"}, {"title": "x", "data_dir": 123}, {"title": "x", "folder": "../outside"}])
def test_api_options_are_validated_before_writing(service, value):
    with pytest.raises(ValueError):
        service.create(value)
    assert not (service.workspace / "studies").exists()


def test_relative_data_path_is_rejected_with_clear_instruction(service):
    with pytest.raises(ValueError, match="absolute data folder"):
        service.create({"title": "relative", "data_dir": "measurements"})


def test_external_path_only_mode_has_no_browser_data_path(service, tmp_path):
    data = tmp_path / "originals"
    data.mkdir()
    item = service.create({"title": "External", "data_dir": str(data), "link_data": False})
    assert item["data"] is None
    assert item["data_mode"] == "external-path"


def test_invalid_and_linked_study_documents_are_skipped(service, tmp_path):
    item = service.create({"title": "Unsafe"})
    folder = service.workspace / item["folder"]
    (folder / "STUDY.md").unlink()
    (folder / "STUDY.md").symlink_to(tmp_path / "outside.md")
    result = service.list()
    assert result["studies"] == [] and result["skipped"] == 1


def test_studies_root_link_is_refused(service, tmp_path):
    (service.workspace / "studies").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError, match="symbolic link"):
        service.list()


def test_unconfigured_server_root_has_an_actionable_diagnostic(tmp_path):
    with pytest.raises(ValueError, match="configured SpectroChemPy workspace"):
        StudyService(tmp_path).list()


def test_distribution_contains_the_exact_shared_file_engine():
    files = save_bridge.bridge_files()
    assert files["scpy_installer_save_bridge/study_files.py"] == (save_bridge.ASSETS.parent.parent / "study_files.py").read_bytes()
    assert "scpy_installer_save_bridge/assistant_service.py" in files
