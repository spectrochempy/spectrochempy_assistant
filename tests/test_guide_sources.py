"""The repository catalogue is sufficient to regenerate its shipped guides."""

import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
GUIDES = ROOT / "src/scpy_installer/assets/workflow_guides"


def run_script(name, root):
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / name), "--root", str(root)],
        capture_output=True,
        text=True,
        cwd=root.parent,
    )


def test_catalogue_validates_without_an_external_source_directory():
    result = run_script("validate_guides.py", GUIDES)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["guides"] == len(json.loads((GUIDES / "catalog.json").read_text())["guides"])
    assert report["scientific_workflow_execution"] == "not_run"


@pytest.mark.parametrize("drift", ["changed", "missing", "extra"])
def test_validator_rejects_generated_file_drift(tmp_path, drift):
    root = tmp_path / "guides"
    shutil.copytree(GUIDES, root)
    guide = root / "guides/general-import.md"
    if drift == "changed":
        guide.write_text("An independent edit that is missing from the source")
    elif drift == "missing":
        guide.unlink()
    else:
        (root / "guides/general-extra.md").write_text("Not in the catalogue")
    assert run_script("validate_guides.py", root).returncode != 0


def test_catalogue_edit_can_add_a_guide_and_generate_its_view(tmp_path):
    root = tmp_path / "guides"
    shutil.copytree(GUIDES, root)
    path = root / "catalog.json"
    catalog = json.loads(path.read_text())
    guide = dict(catalog["guides"][0])
    guide.update(id="general-new", path="guides/general-new.md", title="A new workflow")
    catalog["guides"].append(guide)
    path.write_text(json.dumps(catalog))
    generated = run_script("render_guides.py", root)
    assert generated.returncode == 0, generated.stderr
    assert "A new workflow" in (root / guide["path"]).read_text()
    assert "guides/general-new.md" in (root / "INDEX.md").read_text()
    validated = run_script("validate_guides.py", root)
    assert validated.returncode == 0, validated.stderr
    assert json.loads(validated.stdout)["guides"] == len(catalog["guides"])
