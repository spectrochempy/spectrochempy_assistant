"""Independent projects keep the same study engine without managed environments."""

import json
import os
import subprocess
import sys
import zipfile

import pytest

from scpy_installer.assistant_service import StudyService
from scpy_installer.save_bridge import make_wheel
from scpy_installer.standalone import MARKER, initialize_project, main


def test_project_supports_studies_guides_and_external_data_without_installer(tmp_path):
    workspace = initialize_project(tmp_path / "My project")
    service = StudyService(workspace)
    assert service.list()["studies"] == []
    assert service.list()["agents"] == []
    assert not (workspace.parent / ".spectrochempy-workspace.json").exists()
    assert not (workspace.parent / "env").exists()
    assert (workspace / "skills/spectrochempy-notebooks/SKILL.md").is_file()
    assert (workspace / "AGENTS.md").is_file()
    originals = tmp_path / "measurements"
    originals.mkdir()
    (originals / "unique.dat").write_bytes(b"original")
    item = service.create({"title": "Independent", "data_dir": str(originals), "link_data": False})
    assert service.list()["studies"] == [item]
    assert (originals / "unique.dat").read_bytes() == b"original"
    assert list(originals.iterdir()) == [originals / "unique.dat"]
    assert "../../skills/" in (workspace / item["folder"] / "AGENTS.md").read_text()
    from scpy_installer.guide_service import GuideService
    assert GuideService(service).list()


def test_existing_project_and_instructions_are_never_overwritten(tmp_path):
    root = tmp_path / "existing"
    workspace = initialize_project(root)
    instructions = workspace / "AGENTS.md"
    instructions.write_text("User instructions")
    with pytest.raises(ValueError, match="never overwritten"):
        initialize_project(root)
    assert instructions.read_text() == "User instructions"


def test_symlink_and_invalid_marker_cannot_adopt_another_directory(tmp_path):
    workspace = initialize_project(tmp_path / "project")
    root = workspace.parent
    original = root / MARKER
    saved = tmp_path / "marker.json"
    original.rename(saved)
    original.symlink_to(saved)
    with pytest.raises(ValueError, match="symbolic link"):
        StudyService(workspace).list()
    original.unlink()
    values = json.loads(saved.read_text())
    values["root"] = str(tmp_path / "different")
    original.write_text(json.dumps(values))
    with pytest.raises(ValueError, match="not running"):
        StudyService(workspace).list()


def test_cancel_does_not_create_project(tmp_path, monkeypatch):
    target = tmp_path / "cancelled"
    monkeypatch.setattr("builtins.input", lambda _: "")
    assert main(["init", str(target)]) == 0
    assert not target.exists()


def test_confirmed_cli_initializes_project(tmp_path):
    target = tmp_path / "new"
    assert main(["init", str(target), "--yes"]) == 0
    assert StudyService(target / "workspace").list()["studies"] == []


def test_standalone_project_is_not_accepted_as_an_application_installation(tmp_path):
    from scpy_installer.core import read_installation

    target = tmp_path / "independent"
    initialize_project(target)
    with pytest.raises(ValueError):
        read_installation(target)


def test_incomplete_project_is_not_adopted_and_original_files_survive(tmp_path, monkeypatch):
    from scpy_installer import standalone

    monkeypatch.setattr(standalone, "project_assets", lambda: tmp_path / "missing-assets")
    target = tmp_path / "partial"
    with pytest.raises(OSError):
        initialize_project(target)
    assert not (target / MARKER).exists()
    with pytest.raises(ValueError, match="configured SpectroChemPy workspace"):
        StudyService(target / "workspace").list()
    with pytest.raises(ValueError, match="never overwritten"):
        initialize_project(target)


def test_independent_wheel_has_dependencies_cli_resources_and_no_configurator(tmp_path):
    wheel = make_wheel(tmp_path, standalone=True)
    assert wheel.name.startswith("spectrochempy_assistant_lab-")
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        metadata = archive.read(next(n for n in names if n.endswith("/METADATA"))).decode()
        assert "Requires-Dist: spectrochempy" in metadata
        assert "Requires-Dist: jupyterlab>=4.6,<4.7" in metadata
        assert "Provides-Extra: ai" in metadata
        assert "extra == 'ai'" in metadata
        assert any(n.endswith("/entry_points.txt") for n in names)
        assert "scpy_installer_save_bridge/project_assets/AGENTS.md" in names
        assert "scpy_installer_save_bridge/project_assets/skills/spectrochempy-notebooks/SKILL.md" in names
        assert not any(n.startswith("scpy_installer/") for n in names)
        assert any("jupyter_server_config.d/" in n for n in names)
        assert any("labextensions/" in n and "remoteEntry" in n for n in names)


def test_installed_wheel_prepares_project_and_study_outside_checkout(tmp_path):
    wheel = make_wheel(tmp_path, standalone=True)
    environment = tmp_path / "python"
    subprocess.run([sys.executable, "-m", "venv", "--system-site-packages", str(environment)], check=True)
    scripts = environment / ("Scripts" if os.name == "nt" else "bin")
    python = scripts / ("python.exe" if os.name == "nt" else "python")
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env["PYTHONNOUSERSITE"] = "1"
    subprocess.run([str(python), "-m", "pip", "install", "--no-index", "--no-deps", "--no-cache-dir", str(wheel)],
                   check=True, cwd=tmp_path, env=env, capture_output=True)
    command = scripts / ("spectrochempy-assistant-project.exe" if os.name == "nt" else "spectrochempy-assistant-project")
    project = tmp_path / "project"
    subprocess.run([str(command), "init", str(project), "--yes"], check=True, cwd=tmp_path, env=env, capture_output=True)
    result = subprocess.run([str(python), "-I", "-c", """
import json, sys
from pathlib import Path
from scpy_installer_save_bridge.assistant_service import StudyService
service = StudyService(Path(sys.argv[1]) / 'workspace')
item = service.create({'title': 'Installed wheel'})
assert service.list()['studies'] == [item]
assert 'scpy_installer' not in sys.modules
print(json.dumps(item))
""", str(project)], check=True, cwd=tmp_path, env=env, capture_output=True, text=True)
    assert json.loads(result.stdout)["folder"] == "studies/installed-wheel"
    assert (project / "workspace/skills/spectrochempy-notebooks/SKILL.md").is_file()
