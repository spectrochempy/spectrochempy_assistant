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
    mcp = subparsers.add_parser("mcp", help="Manage local MCP access to an independent project")
    mcp.add_argument("operation", choices=("enable", "revoke", "serve"))
    mcp.add_argument("directory", type=Path, help="Independent project folder")
    mcp.add_argument("--edit", action="store_true", help="Grant notebook editing and saving when enabling MCP")
    mcp.add_argument("--execute", action="store_true", help="Grant arbitrary execution with the notebook kernel permissions")
    mcp.add_argument("--saved-only", action="store_true", help="Serve saved studies without a JupyterLab server")
    args = parser.parse_args(argv)
    if args.action == "mcp":
        from .standalone_agent import run_mcp_command

        try:
            if args.operation != "enable" and (args.edit or args.execute):
                raise ValueError("Use permission options with mcp enable only.")
            if args.saved_only and args.operation != "serve":
                raise ValueError("Use --saved-only with mcp serve only.")
            run_mcp_command(args.directory, args.operation, edit=args.edit, execute=args.execute, saved_only=args.saved_only)
        except (OSError, ValueError) as exc:
            parser.exit(1, f"Project MCP failed: {exc}\n")
        return 0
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
