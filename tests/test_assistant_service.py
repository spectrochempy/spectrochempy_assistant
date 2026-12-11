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
    assert "STUDY.md" in service.chat_context(item["folder"])["context"]


def test_study_chat_is_created_only_on_request_with_fresh_identity(service):
    first = service.create({"title": "First", "language": "fr"})
    second = service.create({"title": "Second"})
    folder = service.workspace / first["folder"]
    before = {path.name: path.read_bytes() for path in folder.iterdir() if path.is_file()}
    context = service.chat_context(first["folder"])
    assert "French" in context["context"] and first["notes"] in context["context"]
    assert not (service.workspace / context["path"]).exists()
    one = service.open_chat(first["folder"])
    two = service.open_chat(second["folder"])
    assert one["created"] and two["created"]
    histories = [json.loads((service.workspace / item["path"]).read_text()) for item in (one, two)]
    assert histories[0]["metadata"]["id"] != histories[1]["metadata"]["id"]
    assert all(history["messages"] == [] and "acp_session_ids" not in history["metadata"] for history in histories)
    assert before == {path.name: path.read_bytes() for path in folder.iterdir() if path.name in before}


def test_reopening_chat_keeps_history_and_connector_session_bytes(service):
    item = service.create({"title": "Keep"})
    opened = service.open_chat(item["folder"])
    path = service.workspace / opened["path"]
    history = json.loads(path.read_text())
    history["messages"] = [{"body": "User draft context", "id": "message-id", "sender": "user", "time": 1.0}]
    history["metadata"]["acp_session_ids"] = {"fake-agent": "fake-session"}
    path.write_text(json.dumps(history))
    before = path.read_bytes()
    assert not service.open_chat(item["folder"])["created"]
    assert path.read_bytes() == before


@pytest.mark.parametrize("study", [None, [], "studies", "studies/..", "studies/../escape", "/tmp/elsewhere", r"studies\elsewhere"])
def test_chat_rejects_paths_outside_recognized_studies(service, study):
    with pytest.raises(ValueError):
        service.open_chat(study)


@pytest.mark.parametrize("content", ["not JSON", "[]", '{"messages": [null], "users": {}, "attachments": {}, "metadata": {}}'])
def test_unrecognized_chat_file_is_preserved(service, content):
    item = service.create({"title": "Existing"})
    path = service.workspace / item["folder"] / "existing.chat"
    path.write_text(content)
    with pytest.raises(ValueError, match="nothing was overwritten"):
        service.open_chat(item["folder"])
    assert path.read_text() == content


def test_chat_link_and_foreign_study_binding_are_refused(service, tmp_path):
    item = service.create({"title": "Bound"})
    path = service.workspace / item["folder"] / "bound.chat"
    original = tmp_path / "other.chat"
    original.write_text("original")
    path.symlink_to(original)
    with pytest.raises(ValueError, match="symbolic link"):
        service.open_chat(item["folder"])
    assert original.read_text() == "original"
    path.unlink()
    service.open_chat(item["folder"])
    history = json.loads(path.read_text())
    history["metadata"]["spectrochempy_study_id"] = "another-study"
    path.write_text(json.dumps(history))
    before = path.read_bytes()
    with pytest.raises(ValueError, match="another study"):
        service.open_chat(item["folder"])
    assert path.read_bytes() == before


def test_simultaneous_chat_open_creates_one_history(service):
    from concurrent.futures import ThreadPoolExecutor

    item = service.create({"title": "Parallel"})
    with ThreadPoolExecutor(max_workers=2) as pool:
        result = list(pool.map(service.open_chat, [item["folder"], item["folder"]]))
    assert sorted(item["created"] for item in result) == [False, True]
    assert result[0]["path"] == result[1]["path"]


def test_ai_preference_survives_new_service_without_account_details(service):
    assert service.preferred_ai() == {'persona_id':None, 'name':None}
    choice = {'persona_id':'jupyter-ai-personas::example_connector::ExamplePersona', 'name':'Example'}
    assert service.remember_ai(choice) == choice
    assert StudyService(service.workspace).preferred_ai() == choice
    replacement = {'persona_id':'jupyter-ai-personas::other::OtherPersona', 'name':'Other'}
    assert service.remember_ai(replacement) == replacement
    assert service.preferred_ai() == replacement


@pytest.mark.parametrize('values', [None, {}, {'persona_id':'Codex','name':'Codex'}, {'persona_id':'jupyter-ai-personas::x::X','name':'x','api_key':'secret'}, {'persona_id':'../outside','name':'x'}])
def test_invalid_ai_preference_never_writes(service, values):
    with pytest.raises(ValueError):
        service.remember_ai(values)
    assert not (service.workspace.parent/'config/assistant-ai.json').exists()


def test_linked_ai_preference_is_not_overwritten(service, tmp_path):
    outside = tmp_path/'outside.json'; outside.write_text('unique data')
    config = service.workspace.parent/'config';config.mkdir()
    (config/'assistant-ai.json').symlink_to(outside)
    with pytest.raises(ValueError, match='symbolic link'):
        service.remember_ai({'persona_id':'jupyter-ai-personas::x::X','name':'x'})
    assert outside.read_text() == 'unique data'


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


@pytest.mark.parametrize("value,expected", [
    ({"kind": "spectrochempy-private-connectors-v1", "status": "ready", "agents": ["codex", "unknown", {}], "secret": "never-export"}, ["codex"]),
    ({"kind": "spectrochempy-private-connectors-v1", "status": "failed", "agents": ["codex"]}, []),
    ([], []),
    ({"agents": "codex"}, []),
])
def test_panel_reports_installed_agents_without_secrets_or_authentication_claims(service, value, expected):
    directory = service.workspace.parent / "connectors"
    directory.mkdir()
    (directory / "state.json").write_text(json.dumps(value))
    result = service.list()
    assert result["agents"] == expected
    assert "never-export" not in json.dumps(result)
