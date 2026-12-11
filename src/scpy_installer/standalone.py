"""Explicit project preparation for the independently installed Lab extension."""

import argparse
import json
import shutil
from pathlib import Path

MARKER = ".spectrochempy-assistant-project.json"
KIND = "spectrochempy-assistant-project-v1"


def project_assets():
    bundled = Path(__file__).parent / "project_assets"
    return bundled if bundled.is_dir() else Path(__file__).parent / "assets"


def initialize_project(directory):
    """Create a new project only; never adopt or overwrite an existing folder."""
    supplied = Path(directory).expanduser().absolute()
    if supplied.exists() or supplied.is_symlink():
        raise ValueError("Choose a new folder. Existing folders and projects are never overwritten.")
    parent = supplied.parent.resolve(strict=True)
    root = parent / supplied.name
    root.mkdir()
    workspace = root / "workspace"
    workspace.mkdir()
    (root / "config").mkdir()
    assets = project_assets()
    shutil.copyfile(assets / "AGENTS.md", workspace / "AGENTS.md")
    shutil.copytree(assets / "skills", workspace / "skills", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (workspace / "studies").mkdir()
    (root / MARKER).write_text(json.dumps({
        "kind": KIND, "root": str(root), "status": "ready",
    }, indent=2) + "\n", encoding="utf-8")
    return workspace


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="action", required=True)
    init = subparsers.add_parser("init", help="Prepare a new project without installing or updating software")
    init.add_argument("directory", type=Path, help="New project folder; its parent must exist")
    init.add_argument("--yes", action="store_true", help="Save the displayed project preparation without prompting")
    args = parser.parse_args(argv)
    target = args.directory.expanduser().absolute()
    print(f"Create project: {target}\nAdd workspace/studies, scientific instructions and config/.\nNo software, account or data folder will be changed.")
    if not args.yes and input("Type Save to continue, or press Enter to cancel: ").strip() != "Save":
        print("Cancelled. No project created.")
        return 0
    try:
        workspace = initialize_project(args.directory)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Project preparation failed: {exc}\n")
    print(f"Open this folder in JupyterLab Desktop using the environment containing the extension:\n{workspace}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
