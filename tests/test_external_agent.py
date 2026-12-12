import json

import pytest

from scpy_installer.external_agent import StudyContext
from scpy_installer.study_files import create_study_files


@pytest.fixture
def workspace(tmp_path):
    root = tmp_path.resolve()
    workspace = root / "workspace"
    workspace.mkdir()
    (root / ".spectrochempy-workspace.json").write_text(json.dumps({
        "kind": "spectrochempy-workspace-prototype-v1",
        "id": "a" * 32, "root": str(root), "status": "ready",
    }))
    create_study_files(workspace, "First study", [])
    create_study_files(workspace, "Second study", [])
    return root


def test_agent_stays_bound_to_original_study(workspace):
    root = workspace / "workspace"
    binding = StudyContext(root, "studies/first-study")
    other = StudyContext(root, "studies/second-study")
    assert binding.snapshot()["kernel_state"] == "not_inspected"
    assert binding.snapshot()["notebook"] == "studies/first-study/first-study.ipynb"
    assert other.snapshot()["study_id"] != binding.identity
    with pytest.raises(ValueError, match="study has changed"):
        StudyContext(root, "studies/second-study", binding.identity)
    record = binding.folder / "study.json"
    data = json.loads(record.read_text())
    record.write_text(json.dumps({**data, "id": "b" * 32}))
    with pytest.raises(ValueError, match="study has changed"):
        binding.snapshot()


def test_external_instructions_stay_with_saved_study(workspace):
    context = StudyContext(workspace / "workspace", "studies/first-study").snapshot()
    assert "Saved context does not establish which objects are loaded" in context["instructions"]
    assert "Use the existing Jupyter notebook tools" not in context["instructions"]


def test_notebook_target_is_available_with_invalid_saved_guides(workspace):
    binding = StudyContext(workspace / "workspace", "studies/first-study")
    (binding.folder / "assistant-context.local.json").write_text("{")
    assert binding.notebook_target()["notebook"] == "studies/first-study/first-study.ipynb"
    with pytest.raises(ValueError):
        binding.snapshot()
