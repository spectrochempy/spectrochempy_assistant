"""Validate the installed environment using a fresh Jupyter kernel."""

import json
import platform
import subprocess
import sys
from contextlib import suppress
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version
from pathlib import Path

import nbformat
from nbclient import NotebookClient


def main():
    root = Path(__file__).resolve().parent
    source = root / "workspace" / "Welcome.ipynb"
    if not source.exists():
        source = root / "workspace" / "Bienvenue.ipynb"
    notebook = nbformat.read(source, as_version=4)
    client = NotebookClient(
        notebook,
        timeout=120,
        kernel_name="spectrochempy",
        resources={"metadata": {"path": str(root / "workspace")}},
    )
    client.execute()
    for cell in notebook.cells:
        if cell.cell_type == "code" and cell.execution_count is None:
            raise RuntimeError("A verification cell was not executed")
    images = sum(
        "image/png" in output.get("data", {})
        for cell in notebook.cells for output in cell.get("outputs", [])
    )
    if images != 2:
        raise RuntimeError(f"Expected two figures, got {images}")
    checks = root / "checks"
    checks.mkdir(exist_ok=True)
    executed = checks / "Welcome.executed.ipynb"
    nbformat.write(notebook, executed)
    checker = root / "workspace" / "skills" / "spectrochempy-notebooks" / "scripts" / "check_notebook.py"
    if checker.is_file():
        subprocess.run([sys.executable, str(checker), str(executed), "--strict"], check=True)
    packages = {}
    for name in (
        "spectrochempy", "jupyterlab", "ipykernel", "nbclient", "nbformat",
        "jupyter-ai", "jupyter-ai-jupyternaut", "jupyter-server-mcp",
    ):
        with suppress(PackageNotFoundError):
            packages[name] = version(name)
    result = {
        "system": platform.platform(),
        "python": sys.version,
        "executable": sys.executable,
        "packages": packages,
        "fresh_kernel": True,
        "figures": images,
    }
    if (root / "SOURCE.json").is_file():
        result["spectrochempy_source"] = json.loads((root / "SOURCE.json").read_text(encoding="utf-8"))
    (root / "diagnostics.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print("SpectroChemPy and Jupyter: verification passed (fresh kernel, two figures).")


if __name__ == "__main__":
    main()
