"""Study generation must never copy or remove linked original measurements."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from scpy_installer import core
from scpy_installer import studies
from scpy_installer import study_files


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    root = tmp_path / "installation"
    root.mkdir()
    (root / "workspace").mkdir()
    (root / core.MARKER).write_text(json.dumps({"kind": core.KIND, "id": "a" * 32, "root": str(root), "status": "ready"}))
    monkeypatch.setattr(studies, "inspect_extensions", lambda *args, **kwargs: {"packages": [{"name": "spectrochempy", "version": "1.4.0"}]})
    return root


@pytest.mark.parametrize("language,heading", [("fr", "Historique de construction"), ("en", "Construction history")])
def test_study_has_notebook_context_versions_and_separate_results(workspace, language, heading):
    folder = studies.create_study(workspace, "Étude polymères", language=language)
    assert folder.name == "etude-polymeres"
    notebook = json.loads((folder / f"{folder.name}.ipynb").read_text(encoding="utf-8"))
    assert notebook["metadata"]["kernelspec"]["name"] == "spectrochempy"
    assert [cell["cell_type"] for cell in notebook["cells"]] == ["markdown", "code"]
    assert notebook["cells"][0]["source"] == "# Étude polymères\n"
    code = notebook["cells"][1]
    assert code["source"] == "import spectrochempy as scp\n"
    assert code["outputs"] == [] and code["execution_count"] is None
    assert heading in (folder / f"{folder.name}-study.md").read_text()
    assert (folder / "results").is_dir() and (folder / "data").is_dir()
    assert "spectrochempy==1.4.0" in (folder / "environment.txt").read_text()
    assert studies.read_study(workspace, folder) == folder


def test_external_link_uses_original_without_copying(workspace, tmp_path):
    data = tmp_path / "outside data"
    data.mkdir()
    (data / "spectrum.csv").write_text("unique measurement")
    folder = studies.create_study(workspace, "Linked", data_dir=data)
    assert (folder / "data").resolve() == data.resolve()
    assert (folder / "data/spectrum.csv").read_text() == "unique measurement"
    assert json.loads((folder / "config.local.json").read_text())["data_dir"] == "data"
    assert "config.local.json" in (folder / ".gitignore").read_text()


def test_external_path_fallback_needs_no_link(workspace, tmp_path):
    data = tmp_path / "external"
    data.mkdir()
    folder = studies.create_study(workspace, "No link", data_dir=data, link_data=False)
    assert not (folder / "data").exists()
    assert json.loads((folder / "config.local.json").read_text())["data_dir"] == str(data)
    assert json.loads((folder / "study.json").read_text())["data_mode"] == "external-path"


def test_existing_study_is_never_overwritten(workspace):
    folder = studies.create_study(workspace, "Existing")
    (folder / f"{folder.name}-study.md").write_text("unique history")
    notebook = folder / f"{folder.name}.ipynb"
    notebook.write_text('{"cells": [{"source": "my existing reading cell", "outputs": ["my result"]}]}')
    original = notebook.read_bytes()
    with pytest.raises(ValueError, match="already exists"):
        studies.create_study(workspace, "Existing")
    assert (folder / f"{folder.name}-study.md").read_text() == "unique history"
    assert notebook.read_bytes() == original


@pytest.mark.parametrize("title", ["", "...", "CON", "lpt1", "line\nbreak"])
def test_invalid_or_reserved_study_names_are_refused(workspace, title):
    with pytest.raises(ValueError):
        studies.create_study(workspace, title)


def test_data_link_cannot_point_to_an_ancestor_of_the_study(workspace):
    with pytest.raises(ValueError, match="does not contain"):
        studies.create_study(workspace, "Recursive", data_dir=workspace)


def test_failure_after_link_creation_preserves_original_data(workspace, tmp_path, monkeypatch):
    data = tmp_path / "measurements"
    data.mkdir()
    (data / "unique.dat").write_bytes(b"unique original")
    original = Path.write_text

    def fail(path, *args, **kwargs):
        if path.name.endswith("-study.md"):
            raise OSError("disk failure")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail)
    with pytest.raises(OSError, match="disk failure"):
        studies.create_study(workspace, "Failed", data_dir=data)
    assert (data / "unique.dat").read_bytes() == b"unique original"
    assert not (workspace / "workspace/studies/failed").exists()


def test_symlink_failure_has_a_clear_path_only_fallback(workspace, tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setattr(studies, "link_directory", lambda *args: (_ for _ in ()).throw(PermissionError("not allowed")))
    with pytest.raises(ValueError, match="without the file-browser link"):
        studies.create_study(workspace, "No permissions", data_dir=data)
    assert data.is_dir()
    assert not (workspace / "workspace/studies/no-permissions").exists()


def test_windows_junction_uses_environment_expansion_not_interpolated_shell_paths(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(study_files.subprocess, "run", lambda command, **kwargs: calls.append((command, kwargs)))
    target = tmp_path / 'data & 100% ! test'
    assert studies.link_directory(tmp_path / "data", target, system="nt") == "junction"
    command, kwargs = calls[0]
    assert isinstance(command, str)
    assert command.endswith('mklink /J "%SCP_STUDY_LINK%" "%SCP_STUDY_TARGET%"')
    assert '\\"' not in command
    assert kwargs["env"]["SCP_STUDY_TARGET"] == str(target)
    assert "/v:off" in command


def test_windows_network_junction_is_refused_with_path_only_option(tmp_path):
    with pytest.raises(ValueError, match="Uncheck"):
        studies.link_directory(tmp_path / "data", r"\\server\share", system="nt")


def test_open_study_reuses_workspace_server_and_does_not_log_token(workspace, monkeypatch):
    folder = studies.create_study(workspace, "Reuse")
    monkeypatch.setattr("scpy_installer.restart.running_servers", lambda root: [{"port": 8915, "token": "test-secret"}])
    monkeypatch.setattr(core, "launch", lambda *args, **kwargs: pytest.fail("Must reuse running server"))
    calls = []
    monkeypatch.setattr(studies.webbrowser, "open", calls.append)
    url = studies.open_study(workspace, folder)
    assert url.endswith("/lab/tree/studies/reuse/reuse.ipynb")
    assert "test-secret" not in url
    assert calls == [url + "?token=test-secret"]


def test_study_choices_only_include_valid_local_studies_without_changing_files(workspace, tmp_path):
    folder = studies.create_study(workspace, "Étude à reprendre")
    before = {path.name: path.read_bytes() for path in folder.iterdir() if path.is_file()}
    invalid = folder.parent / "unfinished"
    invalid.mkdir()
    (invalid / "study.json").write_text("[]")
    foreign = studies.create_study(workspace, "Foreign")
    moved = tmp_path / "foreign"
    foreign.rename(moved)
    (folder.parent / "linked").symlink_to(moved, target_is_directory=True)
    result = studies.list_studies(workspace)
    assert result == {"studies": [{"folder": folder, "title": "Étude à reprendre"}], "skipped": 2}
    assert before == {path.name: path.read_bytes() for path in folder.iterdir() if path.is_file()}


def test_empty_workspace_has_no_study_choices(workspace):
    assert studies.list_studies(workspace) == {"studies": [], "skipped": 0}


def test_legacy_study_remains_readable_without_renaming(workspace, monkeypatch):
    folder = studies.create_study(workspace, "Legacy")
    (folder / "legacy.ipynb").rename(folder / "analysis.ipynb")
    (folder / "legacy-study.md").rename(folder / "STUDY.md")
    record = json.loads((folder / "study.json").read_text())
    record["notebook"] = "analysis.ipynb"
    record.pop("notes")
    (folder / "study.json").write_text(json.dumps(record))
    before = {path.name: path.read_bytes() for path in folder.iterdir() if path.is_file()}
    monkeypatch.setattr("scpy_installer.restart.running_servers", lambda root: [{"port": 8915, "token": "test-secret"}])
    assert studies.open_study(workspace, folder, no_browser=True).endswith("/legacy/analysis.ipynb")
    assert before == {path.name: path.read_bytes() for path in folder.iterdir() if path.is_file()}


@pytest.mark.parametrize("name", ["../escape.ipynb", "/absolute.ipynb", r"..\escape.ipynb", "data/original.ipynb"])
def test_metadata_document_cannot_escape_study(workspace, name):
    folder = studies.create_study(workspace, "Safe")
    record = json.loads((folder / "study.json").read_text())
    record["notebook"] = name
    (folder / "study.json").write_text(json.dumps(record))
    with pytest.raises(ValueError, match="inside the study"):
        studies.read_study(workspace, folder)


def test_open_study_starts_server_when_needed(workspace, monkeypatch):
    folder = studies.create_study(workspace, "Start")
    servers = iter([[], [{"port": 8915, "token": "test-secret"}]])
    monkeypatch.setattr("scpy_installer.restart.running_servers", lambda root: next(servers))
    calls = []
    monkeypatch.setattr(core, "launch", lambda *args, **kwargs: calls.append(kwargs) or SimpleNamespace())
    monkeypatch.setattr("scpy_installer.startup.wait_for_jupyter", lambda *args: None)
    studies.open_study(workspace, folder, no_browser=True)
    assert calls == [{"no_browser": True}]


def test_studies_cannot_escape_through_replaced_folder(workspace, tmp_path):
    (workspace / "workspace/studies").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError, match="stay in"):
        studies.create_study(workspace, "Escape")


def test_software_uninstall_keeps_study_and_linked_originals(workspace, tmp_path):
    data = tmp_path / "originals"
    data.mkdir()
    (data / "unique.dat").write_bytes(b"unique measurement")
    folder = studies.create_study(workspace, "Keep", data_dir=data)
    core.uninstall(workspace)
    assert (folder / f"{folder.name}.ipynb").is_file()
    assert (folder / "data").resolve() == data
    assert (data / "unique.dat").read_bytes() == b"unique measurement"
