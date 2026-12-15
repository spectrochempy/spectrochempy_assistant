"""The panel and installer share study files, without exposing arbitrary documents."""

import json
from types import SimpleNamespace

import pytest

from scpy_installer import assistant_service
from scpy_installer import core
from scpy_installer import save_bridge
from scpy_installer.assistant_service import StudyService


@pytest.fixture
def workspace_service(tmp_path):
    root = tmp_path / "installation"
    root.mkdir()
    workspace = root / "workspace"
    workspace.mkdir()
    (root / core.MARKER).write_text(json.dumps({"kind": core.KIND, "id": "a" * 32, "root": str(root), "status": "ready"}))
    return StudyService(workspace)


@pytest.fixture
def service(workspace_service, monkeypatch):
    monkeypatch.setattr(assistant_service.metadata, "version", lambda name: "1.4.0")
    monkeypatch.setattr(assistant_service.metadata, "distributions", lambda: [SimpleNamespace(name="spectrochempy", version="1.4.0")])
    monkeypatch.setattr(StudyService, "default_data_dir", lambda self: None)
    return workspace_service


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
    code = [c for c in notebook["cells"] if c["cell_type"] == "code"]
    assert all(c["outputs"] == [] and c["execution_count"] is None for c in code)
    assert "read_jcamp('data/demo-ftir.jdx')" in code[1]["source"]
    assert "scp.PCA(n_components=2)" in code[-3]["source"]
    assert "plot_scree()" in code[-2]["source"] and "plot_score()" in code[-1]["source"]
    for cell in code:
        compile(cell["source"], "<demo>", "exec")
    data = (service.workspace / item["data"] / "demo-ftir.jdx").read_text()
    assert "##BLOCKS=12" in data and data.count("##XYDATA=") == 12
    french = service.create({"title": "Exemple", "language": "fr", "demo": True})
    translated = json.loads((service.workspace / french["notebook"]).read_text())
    assert "Comparer deux ACP" in translated["cells"][2]["source"]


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


def test_import_workflow_preview_and_native_save(service):
    study = service.create({"title": "Infrared"})
    folder = service.workspace / study["folder"]
    notebook = service.workspace / study["notebook"]
    before = notebook.read_bytes()
    base = {"study": study["folder"], "study_id": study["study_id"], "variable": "spectra"}
    for suffix, reader, method in [("scp", "auto", "load"), ("spa", "omnic", "read_omnic"),
                                   ("jdx", "jcamp", "read_jcamp"), ("spg", "auto", "read")]:
        name = f"sample's file.{suffix}"
        (folder / "data" / name).write_bytes(b"fixture")
        plan = service.workflow_cell(dict(base, recipe="step-0", reader=reader, source="browser",
                                          path=study["folder"] + "/data/" + name))
        assert plan["notebook"] == study["notebook"]
        assert f"spectra = scp.{method}({('data/' + name)!r})" in plan["code"]
        compile(plan["code"], "preview", "exec")
    assert service.workflow_cell(dict(base, recipe="step-1"))["code"] == "spectra"
    assert service.workflow_cell(dict(base, recipe="step-2"))["code"] == "_ = spectra.plot()"
    values = dict(base, recipe="step-3", filename="sample.scp")
    code = service.workflow_cell(values)["code"]
    destination = folder / "results/sample.scp"
    assert not destination.exists()
    assert before == notebook.read_bytes()
    assert code == 'scp.write(spectra.copy(), "results/sample.scp", overwrite=False)'
    destination.write_bytes(b"keep")
    with pytest.raises(ValueError, match="already"):
        service.workflow_cell(values)
    assert destination.read_bytes() == b"keep"


def test_native_save_cell_preserves_source_and_refuses_a_second_write(workspace_service, monkeypatch):
    service = workspace_service
    scp = pytest.importorskip("spectrochempy")
    item = service.create({"title": "Native save"})
    monkeypatch.chdir(service.workspace / item["folder"])
    code = service.workflow_cell(dict(study=item["folder"], study_id=item["study_id"],
                                      recipe="step-3", variable="ndd", filename="ndd.scp"))["code"]
    ndd = scp.NDDataset([1., 2., 3.], name="original")
    source = ndd.name, ndd.filename
    scope = {"scp": scp, "ndd": ndd}
    exec(code, scope)
    assert (ndd.name, ndd.filename) == source
    with pytest.raises(FileExistsError):
        exec(code, scope)
    assert scp.load("results/ndd.scp").data.tolist() == ndd.data.tolist()


def test_import_workflow_rejects_stale_studies_and_unsafe_names(service):
    study = service.create({"title": "Test"})
    values = dict(study=study["folder"], study_id=study["study_id"], recipe="step-3",
                  variable="X", filename="spectra.scp")
    for change in ({"study_id": "old"}, {"filename": "../raw.scp"}, {"filename": "file.txt"},
                   {"variable": "X; print(0)"}, {"variable": "scp"}, {"variable": "class"},
                   {"variable": "print"}, {"recipe": "unknown"}):
        with pytest.raises(ValueError):
            service.workflow_cell({**values, **change})


def test_picker_switches_data_roots_without_relinking(service, tmp_path, monkeypatch):
    item = service.create({"title": "Infrared"})
    folder = service.workspace / item["folder"]
    config = folder / "config.local.json"
    original = config.read_bytes()
    default = tmp_path / "testdata"
    (default / "IR").mkdir(parents=True)
    (default / "IR/spectrum.spa").write_bytes(b"untouched")
    (folder / "data/sample.jdx").write_bytes(b"study")
    monkeypatch.setattr(service, "default_data_dir", lambda: str(default))
    args = dict(study=item["folder"], location="default", parts=[])
    assert service.directories(args)["entries"] == [{"name": "IR", "directory": True}]
    assert service.directories(dict(args, parts=["IR"]))["entries"] == [
        {"name": "spectrum.spa", "directory": False}]
    assert service.directories(dict(args, location="study"))["entries"] == [
        {"name": "sample.jdx", "directory": False}]
    for parts in ([".."], ["/"], ["IR/.."], ["."], "IR"):
        with pytest.raises(ValueError):
            service.directories(dict(args, parts=parts))
    assert config.read_bytes() == original
    assert (default / "IR/spectrum.spa").read_bytes() == b"untouched"


def test_default_folder_follows_desktop_save_without_restarting_server(tmp_path, monkeypatch):
    config = tmp_path / "config/spectrochempy"
    config.mkdir(parents=True)
    monkeypatch.setenv("SCP_CONFIG_HOME", str(config))
    service = StudyService(tmp_path / "workspace")
    for folder in ("testdata", "measurements"):
        path = str(tmp_path / folder)
        (config / "GeneralPreferences.json").write_text(json.dumps({"GeneralPreferences": {"datadir": path}}))
        assert service.default_data_dir() == path


def test_cell_history_rejects_stale_or_foreign_edits_and_preserves_notebook(service):
    from scpy_installer.study_variants import code_variants

    item = service.create({"title": "Trial"})
    root = service.workspace
    notebook = root / item["notebook"]
    initial = notebook.read_bytes()
    target = dict(study=item["folder"], study_id=item["study_id"], notebook=item["notebook"], cell="cell-1")
    history = code_variants(root, dict(target, action="list"))
    assert not history["versions"]
    change = dict(target, action="append", revision=history["revision"], before="x=1", proposal="x=2")
    code_variants(root, change)
    for invalid in [change, dict(change, cell="../foreign"), dict(change, study_id="foreign"),
                    dict(change, notebook="other.ipynb")]:
        with pytest.raises(ValueError):
            code_variants(root, invalid)
    saved = code_variants(root, dict(target, action="list"))
    assert [(v["before"], v["proposal"]) for v in saved["versions"]] == [("x=1", "x=2")]
    assert notebook.read_bytes() == initial
    (notebook.parent / "variants-cell-2.local.json").symlink_to(notebook)
    with pytest.raises(ValueError):
        code_variants(root, dict(change, cell="cell-2"))
    assert initial == notebook.read_bytes()


def test_study_trash_validates_identity_and_moves_only_the_study(service, tmp_path, monkeypatch):
    import send2trash
    from pathlib import Path

    external = tmp_path / "measurements"
    external.mkdir()
    original = external / "source.txt"
    original.write_text("spectra")
    item = service.create({"title": "Trash test", "data_dir": str(external)})
    folder = service.workspace / item["folder"]
    trash = tmp_path / "trash"
    monkeypatch.setattr(send2trash, "send2trash", lambda path: Path(path).rename(trash))
    request = dict(study=item["folder"], study_id=item["study_id"], confirm=item["title"])
    for invalid in [dict(request, study_id="old"), dict(request, study="studies/../other"),
                    dict(request, confirm="typo")]:
        with pytest.raises(ValueError):
            service.trash(invalid)
    assert folder.is_dir() and not trash.exists()
    service.trash(request)
    assert not folder.exists() and (trash / "study.json").is_file()
    assert original.read_text() == "spectra"


def test_pca_run_snapshot_is_scoped_inert_and_independent_from_code_history(service):
    from scpy_installer.study_variants import code_variants

    item = service.create({"title": "PCA"})
    target = dict(study=item["folder"], study_id=item["study_id"], notebook=item["notebook"], cell="fit")
    def store(action, **fields):
        return code_variants(service.workspace, dict(target, action=action, **fields))

    revision = store("runs")["revision"]
    cells = [dict(id="fit", source="p = scp.PCA(n_components=0.999)\np.fit(X)", count=3, outputs=[{"text": "Result"}]),
             dict(id="plot", source="p.plot_score()", count=4, outputs=[{"png": "iVBORw0KGgo="}])]
    saved = store("snapshot", cells=cells, revision=revision)
    assert store("snapshot", cells=cells, **saved) == saved
    assert len(store("runs")["versions"]) == 1
    assert store("run_index") == {"entries": [
        {"saved": store("runs")["versions"][0]["saved"], "components": "0.999"}
    ]}
    assert not store("list")["versions"]
    with pytest.raises(ValueError):
        store("snapshot", cells=cells, revision=revision)
    cells[1]["outputs"] = [{"html": "<script>"}]
    with pytest.raises(ValueError):
        store("snapshot", cells=cells, **saved)
    assert len(store("runs")["versions"]) == 1


def test_run_checkpoint_keeps_live_edits_separate_and_checks_study(service, tmp_path):
    from scpy_installer.study_variants import code_variants

    item = service.create({"title": "Checkpoint"})
    notebook = service.workspace / item["notebook"]
    original = notebook.read_bytes()
    content = json.loads(original)
    content["cells"].append(dict(cell_type="code", source="print(42)", outputs=[{"text": "42"}]))
    request = dict(study=item["folder"], study_id=item["study_id"], notebook=item["notebook"],
                   action="checkpoint", content=content)
    saved = code_variants(service.workspace, request)
    assert saved["path"].startswith("history/before-run-")
    assert json.loads((notebook.parent / saved["path"]).read_bytes()) == content
    assert code_variants(service.workspace, request) != saved
    assert notebook.read_bytes() == original
    with pytest.raises(ValueError):
        code_variants(service.workspace, dict(request, study_id="other"))
    with pytest.raises(ValueError):
        code_variants(service.workspace, dict(request, content={}))
    history = notebook.parent / "history"
    history.rename(notebook.parent / "previous")
    history.symlink_to(tmp_path)
    with pytest.raises(ValueError):
        code_variants(service.workspace, request)


def test_identical_clean_runs_remain_separately_comparable(service):
    from scpy_installer.study_variants import code_variants, read_run_history

    item = service.create({"title": "Repeat"})
    target = dict(study=item["folder"], study_id=item["study_id"], notebook=item["notebook"], cell="~")
    cells = [dict(id="first", source="x = 1", count=1, outputs=[])]
    for _ in range(2):
        revision = code_variants(service.workspace, dict(target, action="run_index"))["revision"]
        code_variants(service.workspace, dict(target, action="snapshot", revision=revision, cells=cells))
    result = read_run_history(service.workspace, target, dict(action="list_notebook_runs"))
    assert result["total"] == 2
    assert len({run["run_id"] for run in result["runs"]}) == 2


def test_layout_history_round_trip_and_path_checks(service, tmp_path):
    from scpy_installer.study_variants import code_variants

    item = service.create({"title": "Layout"})
    notebook = service.workspace / item["notebook"]
    original = notebook.read_bytes()
    content = json.loads(original)
    content["cells"][0]["source"] = "Live edits"
    links = [{"links": {"step-1": ["first"]}}]
    target = dict(study=item["folder"], study_id=item["study_id"], notebook=item["notebook"])

    def call(action, **kwargs):
        return code_variants(service.workspace, dict(target, action=action, **kwargs))

    assert call("layouts")["versions"] == []
    for reason in ("organize", "restore"):
        path = notebook.parent / call("save_layout", reason=reason, content=content, links=links)["path"]
        assert path.name in call("layouts")["versions"]
        assert call("load_layout", name=path.name) == {"content": content, "links": links}
    assert notebook.read_bytes() == original
    with pytest.raises(ValueError):
        call("load_layout", name="../study.json")
    path.rename(tmp_path / "outside")
    path.symlink_to(tmp_path / "outside")
    assert path.name not in call("layouts")["versions"]
    with pytest.raises(ValueError):
        call("load_layout", name=path.name)


@pytest.mark.parametrize("scope", ["~", "fit"])
def test_run_history_rotates_by_size_without_losing_previous_runs(service, monkeypatch, scope):
    from scpy_installer import study_variants

    item = service.create({"title": "Short history"})
    target = dict(study=item["folder"], study_id=item["study_id"], notebook=item["notebook"], cell=scope)
    monkeypatch.setattr(study_variants, "RUN_LIMIT", 1500)

    def store(action, **fields):
        return study_variants.code_variants(service.workspace, dict(target, action=action, **fields))

    revision = store("runs")["revision"]
    for count in range(1, 4):
        cells = [dict(id="fit", source="print(x)", count=count, outputs=[{"text": "é" * 200}])]
        revision = store("snapshot", cells=cells, revision=revision)["revision"]
    history = store("runs")
    assert [v["cells"][0]["count"] for v in history["versions"]] == [2, 3]
    cells[0]["outputs"] = [{"text": "x" * 1000}]
    revision = store("snapshot", cells=cells, revision=revision)["revision"]
    history = store("runs")
    assert len(history["versions"]) == 1
    cells[0]["outputs"] = [{"text": "x" * 1600}]
    with pytest.raises(ValueError, match="exceeds"):
        store("snapshot", cells=cells, revision=revision)
    assert store("runs") == history


@pytest.mark.parametrize("by_size", [False, True])
def test_mcp_keeps_run_ids_after_eviction(service, monkeypatch, by_size):
    from scpy_installer import study_variants

    item = service.create({"title": "Stable IDs"})
    target = dict(study=item["folder"], study_id=item["study_id"], notebook=item["notebook"], cell="~")
    monkeypatch.setattr(study_variants, "RUN_LIMIT" if by_size else "RUN_COUNT", 1500 if by_size else 2)

    def store(action, **fields):
        return study_variants.code_variants(service.workspace, dict(target, action=action, **fields))

    def read(action, **fields):
        return study_variants.read_run_history(service.workspace, target, dict(action=action, **fields))

    revision = store("runs")["revision"]
    for count in range(1, 4):
        cells = [dict(id="fit", source="print(x)", count=count, outputs=[{"text": "x" * 400}])]
        revision = store("snapshot", cells=cells, revision=revision)["revision"]
        if count == 2:
            kept, expired = [r["run_id"] for r in read("list_notebook_runs")["runs"]]
    assert read("list_notebook_runs")["runs"][1]["run_id"] == kept
    read("read_notebook_run", run_id=kept)
    with pytest.raises(ValueError, match="unavailable"):
        read("read_notebook_run", run_id=expired)


def test_partial_run_layout_stays_separate_from_execution_evidence(service):
    from scpy_installer.study_variants import code_variants

    item = service.create({"title": "Partial run"})
    target = dict(study=item["folder"], study_id=item["study_id"], notebook=item["notebook"], cell="~")

    def store(action, **fields):
        return code_variants(service.workspace, dict(target, action=action, **fields))

    cells = [dict(id="code", source="print(1)", count=1, outputs=[{"text": "1"}])]
    code = dict(id="code", source="print(1)", type="code")
    layout = [dict(id="intro", source="Notes", type="markdown"), code,
              dict(id="extra", source="x = 5", type="code"), dict(id="raw", source="", type="raw")]
    rev = store("runs")["revision"]
    rev = store("snapshot", revision=rev, cells=cells)["revision"]
    for invalid in [[], [code, code], [dict(code, type="raw")], [dict(code, source="print(2)")],
                    [dict(code, outputs=[])], [dict(code, type="html")]]:
        with pytest.raises(ValueError):
            store("snapshot", revision=rev, cells=cells, layout=invalid)
    store("snapshot", revision=rev, cells=cells, layout=layout)
    old, new = store("runs")["versions"]
    assert "layout" not in old
    assert new["layout"] == layout and new["cells"] == cells
