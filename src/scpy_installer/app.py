"""Command-line workspace tools and compatibility launcher for Electron Desktop."""

import argparse
import json
import sys
import time
from pathlib import Path
from scpy_installer.connectors import AGENTS
from scpy_installer.core import Installer
from scpy_installer.core import configure_existing
from scpy_installer.core import launch
from scpy_installer.core import read_installation
from scpy_installer.core import uninstall
from scpy_installer.management import inspect_extensions
from scpy_installer.management import manage_extension
from scpy_installer.plugins import OFFICIAL
from scpy_installer.plugins import install_plugins
from scpy_installer.recovery import list_snapshots
from scpy_installer.recovery import restore_snapshot
from scpy_installer.startup import wait_for_jupyter
from scpy_installer.studies import create_study
from scpy_installer.studies import open_study
from scpy_installer.desktop_launcher import launch_desktop


def uninstall_candidate(installed, destination):
    for candidate in (installed, destination):
        if not candidate:
            continue
        try:
            root, _ = read_installation(candidate)
        except ValueError:
            continue
        return root
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--install", metavar="FOLDER", type=Path)
    action.add_argument("--uninstall", metavar="FOLDER", type=Path)
    action.add_argument("--configure-connectors", metavar="FOLDER", type=Path)
    action.add_argument("--install-plugins", metavar="FOLDER", type=Path)
    action.add_argument("--launch", metavar="FOLDER", type=Path)
    parser.add_argument("--no-browser", action="store_true")
    action.add_argument("--new-study", metavar="WORKSPACE", type=Path)
    action.add_argument("--open-study", metavar="WORKSPACE", type=Path)
    parser.add_argument("--study-title")
    parser.add_argument("--study-folder", type=Path)
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--no-data-link", action="store_true")
    parser.add_argument("--study-language", choices=("en", "fr"), default="en")
    action.add_argument("--list-restore-points", metavar="FOLDER", type=Path)
    action.add_argument("--restore-software", metavar="FOLDER", type=Path)
    parser.add_argument("--restore-point", metavar="ID")
    action.add_argument("--list-extensions", metavar="FOLDER", type=Path)
    action.add_argument("--manage-extension", metavar="FOLDER", type=Path)
    parser.add_argument("--kind", choices=("plugins", "connectors"))
    parser.add_argument("--component")
    parser.add_argument("--operation", choices=("update", "uninstall"))
    parser.add_argument("--replacement", metavar="WHEEL_OR_PROJECT")
    parser.add_argument("--plugins", nargs="+", choices=list(OFFICIAL))
    parser.add_argument("--external-plugin", action="append", default=[], metavar="PACKAGE_OR_PATH")
    parser.add_argument("--connectors", nargs="+", choices=list(AGENTS))
    version_group = parser.add_mutually_exclusive_group()
    version_group.add_argument("--scp-version", metavar="VERSION")
    version_group.add_argument("--scp-source", type=Path, metavar="FOLDER")
    version_group.add_argument("--scp-github", metavar="REF", help="Download a branch, tag or commit from the official GitHub repository")
    parser.add_argument("--with-ai", action="store_true", help="Install Jupyter AI and Jupyternaut")
    parser.add_argument("--no-shortcut", action="store_true", help="Do not create a Linux menu shortcut")
    parser.add_argument("--yes", action="store_true", help="Confirm uninstall (your data will be kept)")
    args = parser.parse_args()
    try:
        if args.install:
            Installer(args.install, ai=args.with_ai, shortcut=not args.no_shortcut, connectors=args.connectors or (["codex"] if args.with_ai else []), scp_version=args.scp_version, scp_source=args.scp_source, scp_github=args.scp_github).run()
            return 0
        if args.launch:
            root, manifest = read_installation(args.launch)
            if manifest.get("status") != "ready":
                raise ValueError("Choose a ready workspace")
            print("Starting JupyterLab...", flush=True)
            started = time.time()
            process = launch(root, no_browser=args.no_browser)
            print("JupyterLab is ready: " + wait_for_jupyter(root, process, started), flush=True)
            return 0
        if args.new_study:
            if not args.study_title:
                parser.error("--study-title is required")
            print(create_study(args.new_study, args.study_title, language=args.study_language, data_dir=args.data_dir, link_data=not args.no_data_link))
            return 0
        if args.open_study:
            if not args.study_folder:
                parser.error("--study-folder is required")
            print(open_study(args.open_study, args.study_folder, no_browser=args.no_browser))
            return 0
        if args.list_restore_points:
            print(json.dumps(list_snapshots(args.list_restore_points), indent=2))
            return 0
        if args.restore_software:
            if not args.yes or not args.restore_point:
                parser.error("--restore-point and --yes are required to restore software")
            restore_snapshot(args.restore_software, args.restore_point)
            return 0
        if args.list_extensions:
            print(json.dumps(inspect_extensions(args.list_extensions), indent=2))
            return 0
        if args.manage_extension:
            if not all((args.kind, args.component, args.operation)):
                parser.error("--kind, --component and --operation are required")
            if args.operation == "uninstall" and not args.yes:
                parser.error("--yes is required to uninstall an extension")
            manage_extension(args.manage_extension, args.kind, args.component, args.operation, source=args.replacement)
            return 0
        if args.install_plugins:
            install_plugins(args.install_plugins, args.plugins or [], args.external_plugin)
            return 0
        if args.configure_connectors:
            configure_existing(args.configure_connectors, args.connectors or ["codex"])
            return 0
        if args.uninstall:
            if not args.yes:
                parser.error("--yes is required to confirm uninstall")
            saved = uninstall(args.uninstall)
            print(f"Software removed; data kept in: {saved}")
            return 0
        return launch_desktop()
    except Exception as exc:
        print(f"SpectroChemPy Assistant failed: {exc}", file=sys.stderr)
        return 1
