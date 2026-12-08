"""Ship the transferred notebook guidance and generate clean, consistent workspaces."""

import importlib.util
import json
import os
from pathlib import Path

import pytest

from scpy_installer.connectors import _connection_guide
from scpy_installer.core import ASSETS
from scpy_installer.core import welcome_notebook
from scpy_installer.core import write_workspace_templates

SKILL = Path("skills/spectrochempy-notebooks/SKILL.md")
CHECKER = Path("skills/spectrochempy-notebooks/scripts/check_notebook.py")


def checker_module():
    spec = importlib.util.spec_from_file_location("notebook_checker", ASSETS / CHECKER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("ai", [False, True])
def test_workspace_templates_include_referenced_skill_and_clean_notebook(tmp_path, ai):
    write_workspace_templates(tmp_path, ai)
    workspace = tmp_path / "workspace"
    assert (workspace / SKILL).is_file()
    assert (workspace / CHECKER).is_file()
    assert SKILL.as_posix() in (workspace / "AGENTS.md").read_text(encoding="utf-8")
    assert "Jupyter MCP" in (workspace / SKILL).read_text(encoding="utf-8")
    notebook = json.loads((workspace / "Welcome.ipynb").read_text(encoding="utf-8"))
    original = json.loads((ASSETS / "Welcome.ipynb").read_text(encoding="utf-8"))
    cells = [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]
    assert [cell["source"] for cell in cells] == [cell["source"] for cell in original["cells"] if cell["cell_type"] == "code"]
    assert all(cell["execution_count"] is None and not cell["outputs"] for cell in cells)
    assert (workspace / "AI-CONNECTIONS.md").is_file()
    text = json.dumps(notebook)
    assert "Install AI connectors..." in text if not ai else "Jupyter Chat" in text
    assert "/home/christian" not in text


def test_template_generation_preserves_existing_user_notebook(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    user_file = workspace / "Welcome.ipynb"
    user_file.write_text("user notebook")
    with pytest.raises(ValueError, match="will not be overwritten"):
        write_workspace_templates(tmp_path, False)
    assert user_file.read_text(encoding="utf-8") == "user notebook"
    assert not (workspace / "AGENTS.md").exists()


def test_rendering_welcome_does_not_change_supplied_template():
    original = (ASSETS / "Welcome.ipynb").read_bytes()
    welcome_notebook(False)
    welcome_notebook(True)
    assert (ASSETS / "Welcome.ipynb").read_bytes() == original


def test_connection_guide_is_generated_for_selected_private_agents(tmp_path):
    write_workspace_templates(tmp_path, True)
    _connection_guide(tmp_path, ["codex"])
    guide = (tmp_path / "workspace" / "AI-CONNECTIONS.md").read_text(encoding="utf-8")
    assert str(tmp_path / "start.py") in guide
    expected = "'--agent-login' 'codex'" if os.name == "nt" else "--agent-login codex"
    assert expected in guide
    assert "No optional AI agent connector" not in guide
    assert "/home/christian/SpectroChemPy-Workspace" not in guide


def test_notebook_checker_distinguishes_review_findings_and_errors():
    checker = checker_module()
    findings = checker.inspect_cell({"source": "import numpy as np\nx = raw.data", "execution_count": None}, 2)
    assert len(findings) == 3
    assert {severity for severity, _ in findings} == {"REVIEW"}
    errors = checker.inspect_cell({"source": "if :", "execution_count": 1}, 3)
    assert any(severity == "ERROR" for severity, _ in errors)
    executed = {"source": "raw", "execution_count": 1, "outputs": [{"output_type": "error", "ename": "ValueError", "evalue": "bad input"}]}
    assert any(severity == "ERROR" for severity, _ in checker.inspect_cell(executed, 4))
