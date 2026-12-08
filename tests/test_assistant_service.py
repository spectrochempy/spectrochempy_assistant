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
    assert item["notebook"] == "studies/etude-api/etude-api.ipynb"
    assert item["notes"] == "studies/etude-api/etude-api-study.md"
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
    (folder / "unsafe-study.md").unlink()
    (folder / "unsafe-study.md").symlink_to(tmp_path / "outside.md")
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


def test_directory_browse_lists_external_subfolders_without_reading_measurements(service, tmp_path):
    directory = tmp_path / "external measurements"
    directory.mkdir()
    (directory / "Bruker").mkdir()
    (directory / "IR").mkdir()
    original = directory / "original.dat"
    original.write_bytes(b"unique measurement")
    result = service.directories({"path": str(directory)})
    assert result["path"] == str(directory)
    assert result["parent"] == str(tmp_path)
    assert [item["name"] for item in result["folders"]] == ["Bruker", "IR"]
    assert original.read_bytes() == b"unique measurement"
    assert not (service.workspace / "studies").exists()


@pytest.mark.parametrize("values", [None, [], {"path": 123}, {"path": "relative"}, {"path": "", "unexpected": True}])
def test_directory_browse_rejects_bad_requests(service, values):
    with pytest.raises(ValueError):
        service.directories(values)


def test_directory_browse_rejects_file_and_missing_path(service, tmp_path):
    file = tmp_path / "measurement.dat"
    file.write_bytes(b"original")
    with pytest.raises(ValueError, match="not a file"):
        service.directories({"path": str(file)})
    with pytest.raises(FileNotFoundError):
        service.directories({"path": str(tmp_path / "missing")})


def test_legacy_study_is_listed_with_its_existing_documents(service):
    item = service.create({"title": "Legacy"})
    folder = service.workspace / item["folder"]
    (folder / "legacy.ipynb").rename(folder / "analysis.ipynb")
    (folder / "legacy-study.md").rename(folder / "STUDY.md")
    record = json.loads((folder / "study.json").read_text())
    record["notebook"] = "analysis.ipynb"
    record.pop("notes")
    (folder / "study.json").write_text(json.dumps(record))
    listed = service.list()["studies"][0]
    assert listed["notebook"].endswith("/analysis.ipynb")
    assert listed["notes"].endswith("/STUDY.md")
