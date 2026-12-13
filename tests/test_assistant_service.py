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
    monkeypatch.setattr(StudyService, "default_data_dir", lambda self: None)
    return StudyService(workspace)


def test_create_then_list_returns_relative_notebook_and_notes(service):
    item = service.create({"title": "Étude API", "language": "fr"})
    assert item["folder"] == "studies/etude-api"
    assert item["notebook"] == "studies/etude-api/etude-api.ipynb"
    assert item["notes"] == "studies/etude-api/etude-api-study.md"
    assert service.list()["studies"] == [item]
    assert service.list()["spectrochempy"] == "1.4.0"


def test_nonfinite_project_value_cannot_break_other_studies(service):
    healthy = service.create({"title": "Healthy"})
    damaged = service.create({"title": "Damaged"})
    path = service.workspace / damaged["folder"] / "study.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    record["project"] = {"datasets": {"X": {"shape": ["overflow"]}}}
    raw = json.dumps(record).replace('"overflow"', "1e999")
    path.write_text(raw, encoding="utf-8")

    inventory = service.list()
    json.dumps(inventory, allow_nan=False)
    assert healthy in inventory["studies"]
    assert {**damaged, "project": {}} in inventory["studies"]
    assert path.read_text(encoding="utf-8") == raw


def test_create_ftir_example_writes_only_study_local_data(service, tmp_path):
    original = tmp_path / "measurements"
    original.mkdir()
    with pytest.raises(ValueError, match="own synthetic data"):
        service.create({"title": "FTIR example", "demo": True, "data_dir": str(original)})
    assert not list(original.iterdir())
    assert not (service.workspace / "studies").exists()

    item = service.create({"title": "FTIR example", "demo": True})
    notebook = json.loads((service.workspace / item["notebook"]).read_text())
    assert "read_jcamp('data/demo-ftir.jdx')" in notebook["cells"][-1]["source"]
    assert notebook["cells"][-1]["outputs"] == []
    assert (service.workspace / item["data"] / "demo-ftir.jdx").is_file()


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
    assert "scpy_installer_save_bridge/desktop_examples.py" in files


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




















def test_selected_data_uses_external_mapping_without_writes(service, tmp_path):
    data = tmp_path / 'external originals'
    data.mkdir()
    spectrum = data / "sample ' quoted.spg"
    spectrum.write_bytes(b'untouched')
    study = service.create({'title': 'Chosen', 'language': 'fr', 'data_dir': str(data), 'link_data': False})
    notebook = service.workspace / study['notebook']
    before = notebook.read_bytes()
    result = service.selected_data({'study': study['folder'], 'path': str(spectrum), 'source': 'server'})
    assert result['notebook'] == study['notebook']
    assert result['markdown'].startswith('## Données')
    assert 'local["data_dir"]' in result['options'][0]['code']
    assert str(data) not in result['options'][0]['code']
    namespace = {}
    import os
    original = os.getcwd()
    try:
        os.chdir(notebook.parent)
        exec(result['options'][0]['code'], namespace)
    finally:
        os.chdir(original)
    assert spectrum.samefile(namespace['selected_data_path'])
    assert notebook.read_bytes() == before
    assert spectrum.read_bytes() == b'untouched'


def test_selected_data_folder_explicit_bruker_options_and_unknown_paths(service):
    study = service.create({'title': 'NMR'})
    folder = service.workspace / study['folder'] / 'data'
    (folder / 'acqus').write_text('test fixture, not spectra')
    for name in ['fid', 'ser']:
        (folder / name).write_bytes(b'original')
    result = service.selected_data({'study': study['folder'], 'path': study['folder'] + '/data', 'source': 'browser'})
    assert [option['id'] for option in result['options']] == ['path', 'fid', 'ser']
    assert 'protocol="topspin"' in result['options'][1]['code']
    assert 'remove_digital_filter=False, remove_dc_offset=False' in result['options'][1]['code']
    assert 'local["data_dir"]' in result['options'][0]['code']
    (folder / 'unknown.bin').write_bytes(b'test')
    result = service.selected_data({'study': study['folder'], 'path': study['folder'] + '/data/unknown.bin', 'source': 'browser'})
    assert len(result['options']) == 1


@pytest.mark.parametrize('path', ['../private', '/absolute', 'studies/a/../x', 'C:/data', 'studies\\a', ''])
def test_selected_data_rejects_non_browser_paths(service, path):
    study = service.create({'title': 'Validate'})
    with pytest.raises(ValueError):
        service.selected_data({'study': study['folder'], 'path': path, 'source': 'browser'})


def test_selected_data_missing_and_missing_plugin(service, monkeypatch):
    study = service.create({'title': 'Validate'})
    with pytest.raises(FileNotFoundError):
        service.selected_data({'study': study['folder'], 'path': 'missing', 'source': 'browser'})
    folder = service.workspace / study['folder'] / 'data'
    (folder / 'acqus').write_text('fixture')
    (folder / 'fid').write_bytes(b'original')
    def missing(name):
        raise assistant_service.metadata.PackageNotFoundError(name)
    monkeypatch.setattr(assistant_service.metadata, 'version', missing)
    result = service.selected_data({'study': study['folder'], 'path': study['folder'] + '/data', 'source': 'browser'})
    assert [option['id'] for option in result['options']] == ['path']


def test_installed_public_default_datadir_is_exposed_without_overriding_studies(service, monkeypatch):
    monkeypatch.setattr(StudyService, "default_data_dir", lambda self: "/example/scp-data")
    study = service.create({"title": "Existing"})
    before = (service.workspace / study["folder"] / "config.local.json").read_bytes()
    assert service.list()["default_data_dir"] == "/example/scp-data"
    assert (service.workspace / study["folder"] / "config.local.json").read_bytes() == before


def test_browsing_existing_studies_leaves_legacy_conversations_and_provider_files_intact(service):
    study = service.create({"title": "Earlier study"})
    directory = service.workspace / study["folder"]
    files = {
        directory / "earlier-study.chat": b'{"messages":[{"body":"preserve me"}]}',
        directory / "attachments.json": b'{"file":"sample"}',
        service.workspace.parent / "config/assistant-ai.json": b'{"name":"old persona"}',
        service.workspace.parent / "config/runtime/scpy-restart/legacy.json": b'{"inputs":{"abc":{"text":"draft"}}}',
    }
    for file, contents in files.items():
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(contents)
    assert service.list()["studies"][0]["folder"] == study["folder"]
    for file, contents in files.items():
        assert file.read_bytes() == contents


def test_panel_inventory_skips_scientific_import(service, monkeypatch):
    monkeypatch.setattr(StudyService, "default_data_dir", lambda self: pytest.fail("unexpected scientific import"))
    service.create({"title": "Existing"})
    inventory = service.list(include_data_dir=False)
    assert inventory["default_data_dir"] is None
    assert inventory["studies"][0]["title"] == "Existing"
