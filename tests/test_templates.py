"""Ship the transferred notebook guidance and generate clean, consistent workspaces."""

import importlib.util
import json
import os
from pathlib import Path

import pytest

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


def test_workspace_templates_include_referenced_skill_and_clean_notebook(tmp_path):
    write_workspace_templates(tmp_path)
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
    assert not (workspace / "AI-CONNECTIONS.md").exists()
    text = json.dumps(notebook)
    assert "optional external agent" in text
    assert "Jupyter Chat" not in text
    assert "/home/christian" not in text


def test_template_generation_preserves_existing_user_notebook(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    user_file = workspace / "Welcome.ipynb"
    user_file.write_text("user notebook")
    with pytest.raises(ValueError, match="will not be overwritten"):
        write_workspace_templates(tmp_path)
    assert user_file.read_text(encoding="utf-8") == "user notebook"
    assert not (workspace / "AGENTS.md").exists()


def test_rendering_welcome_does_not_change_supplied_template():
    original = (ASSETS / "Welcome.ipynb").read_bytes()
    welcome_notebook()
    welcome_notebook()
    assert (ASSETS / "Welcome.ipynb").read_bytes() == original




def test_notebook_checker_distinguishes_review_findings_and_errors():
    checker = checker_module()
    findings = checker.inspect_cell({"source": "import numpy as np\nx = raw.data", "execution_count": None}, 2)
    assert len(findings) == 3
    assert {severity for severity, _ in findings} == {"REVIEW"}
    errors = checker.inspect_cell({"source": "if :", "execution_count": 1}, 3)
    assert any(severity == "ERROR" for severity, _ in errors)
    executed = {"source": "raw", "execution_count": 1, "outputs": [{"output_type": "error", "ename": "ValueError", "evalue": "bad input"}]}
    assert any(severity == "ERROR" for severity, _ in checker.inspect_cell(executed, 4))
