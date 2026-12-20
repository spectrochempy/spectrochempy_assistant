"""Private JSON command boundary for the local desktop feasibility prototype."""

import argparse
import contextlib
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

from scpy_installer.core import DesktopCompatibilityError, launch, read_installation
from scpy_installer.desktop_examples import add_demo_material, add_nmr_material, demo_spectrum, downloaded_gallery_starter
from scpy_installer.management import inspect_extensions
from scpy_installer.restart import _bridge_request, running_servers, save_before_restart, stop_servers
from scpy_installer.startup import wait_for_jupyter
from scpy_installer.studies import create_study, list_studies, read_study
from scpy_installer.study_files import study_documents


def workspace_status(root, *, quick=False):
    root, manifest = read_installation(root)
    result = {"root": str(root), "status": manifest.get("status"), "studies": [], "versions": []}
    if result["status"] != "ready":
        return result
    result["studies"] = [
        {"name": item["folder"].name, "title": item["title"]}
        for item in list_studies(root)["studies"]
    ]
    if quick:
        from scpy_installer.scientific_updates import policies

        result["check_latest"] = manifest.get("auto_update_latest", True) and any(
            rule["channel"] == "latest" for rule in policies(manifest).values()
        )
        return result
    try:
        inventory = inspect_extensions(root, emit=lambda line: None)
        wanted = {"spectrochempy", "jupyterlab"} | {item["id"] for item in inventory["plugins"]}
        result["versions"] = [item for item in inventory["packages"] if item["name"] in wanted]
    except Exception:
        result["inventory_error"] = "Installed versions are unavailable. Open Manage software to inspect this workspace."
    return result


def agent_workspace_diagnostics(root):
    from packaging.specifiers import SpecifierSet
    from scpy_installer.management import normalize

    root, manifest = read_installation(root)
    result = {"status": manifest.get("status"), "versions": {}, "plugins": [], "incompatibilities": []}
    if result["status"] != "ready":
        return result
    try:
        inventory = inspect_extensions(root, emit=lambda line: None)
    except Exception:
        return {**result, "inventory_status": "unavailable"}
    result["inventory_status"] = "available"
    installed = {normalize(item["name"]): item["version"] for item in inventory["packages"]}
    for name, supported in {"jupyterlab": ">=4.6,<5", "spectrochempy": ">=1.4,<2"}.items():
        version = installed.get(name)
        result["versions"][name] = version
        if version is None or not SpecifierSet(supported).contains(version, prereleases=True):
            result["incompatibilities"].append({"package": name, "required": supported, "installed": version})
    result["plugins"] = [
        {key: item[key] for key in ("id", "name", "version")}
        for item in inventory["plugins"]
    ]
    return result


def open_study(root, name=None, port=None):
    from scpy_installer.recovery import WorkspaceOperationBusy, check_recovery

    deadline = time.monotonic() + 5
    while True:
        check_recovery(Path(root).resolve())
        root, manifest = read_installation(root)
        folder = read_study(root, root / "workspace" / "studies" / name) if name else None
        record = json.loads((folder / "study.json").read_text(encoding="utf-8")) if folder else {}
        servers = running_servers(root)
        if servers:
            break
        started = time.time()
        try:
            process = launch(root, no_browser=True, port=port, desktop=True)
        except WorkspaceOperationBusy as exc:
            # Home reads installed versions in the background under this same lock.
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise DesktopCompatibilityError(str(exc)) from None
            time.sleep(min(0.1, remaining))
            continue
        wait_for_jupyter(root, process, started)
        servers = running_servers(root)
        break
    if len(servers) > 1:
        raise ValueError("Several servers use this workspace. Keep one server before opening it in Desktop.")
    if len(servers) != 1:
        raise RuntimeError("A unique local JupyterLab connection could not be found. See logs/jupyter.log.")
    server = servers[0]
    try:
        capabilities = _bridge_request(server, "capabilities")
    except RuntimeError:
        capabilities = {}
    if not capabilities.get("desktop"):
        raise DesktopCompatibilityError("This workspace is running without Desktop support. Save your work and close JupyterLab, then reopen the study here. No server or kernel was restarted.")
    if manifest.get("ai") is True and not capabilities.get("integrated_chat_retired"):
        raise DesktopCompatibilityError("This workspace is running with the former integrated chat. Save your work and close JupyterLab, then reopen the study to apply the workspace upgrade.")
    if port is not None and server["port"] != port:
        raise RuntimeError("The previous workspace port is unavailable. The server was left running; reopen it from the configurator.")
    notebook = (folder / study_documents(folder, record)["notebook"]).relative_to(root / "workspace").as_posix() if folder else None
    return {
        "url": f"http://127.0.0.1:{server['port']}/lab?" + urlencode({"token": server["token"]}),
        "notebook": notebook,
        "root": str(root),
        "port": server["port"],
        "study": folder.name if folder else None,
        "study_id": record.get("id"),
    }



def _record_process_exited(record):
    """Recognize a dead POSIX process without modifying its runtime files.

    PID reuse, inaccessible metadata and unsupported platforms remain ambiguous.
    Never use os.kill(pid, 0) on Windows: there it can terminate the process.
    """
    if os.name != "posix" or record.is_symlink():
        return False
    try:
        metadata = json.loads(record.read_text(encoding="utf-8"))
        pid = metadata.get("pid") if isinstance(metadata, dict) else None
        if type(pid) is not int or pid <= 0 or record.name != f"jpserver-{pid}.json":
            return False
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except (OSError, ValueError, OverflowError):
        return False
    return False


def _session_servers(root):
    root, manifest = read_installation(root)
    servers = running_servers(root) if manifest.get("status") == "ready" else []
    reachable = {Path(server["runtime"]).resolve() for server in servers if isinstance(server.get("runtime"), str)}
    # A missing server record is the normal result of JupyterLab shutdown.
    # A leftover record is harmless only when its matching process is confirmed
    # dead. An unreachable API alone cannot authorize shutdown or software changes.
    for record in (root / "config" / "runtime").glob("jpserver-*.json"):
        if (re.fullmatch(r"jpserver-[0-9]+\.json", record.name)
                and record.resolve() not in reachable and not _record_process_exited(record)):
            raise DesktopCompatibilityError("JupyterLab has a server record but cannot confirm its state. Retry after shutdown finishes, or check its window and log. Desktop remains open.")
    return servers


def session_state(root):
    return {"running": bool(_session_servers(root))}


def recovery_state(root, key):
    """Return receipt status only; never export draft bodies to Desktop state."""
    root, _ = read_installation(root)
    if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_-]{32}", key):
        raise DesktopCompatibilityError("Invalid draft recovery reference. No files were changed.")
    directory = root
    for part in ("config", "runtime", "scpy-restart"):
        directory = directory / part
        if directory.is_symlink():
            raise DesktopCompatibilityError("The draft recovery folder is linked. No files were changed.")
    record = directory / (key + ".json")
    if record.is_symlink():
        raise DesktopCompatibilityError("The draft recovery record is linked. No files were changed.")
    try:
        if record.stat().st_size > 10 * 1024 * 1024:
            raise ValueError("Oversized receipt")
        value = json.loads(record.read_text(encoding="utf-8"))
        if not isinstance(value, dict) or not isinstance(value.get("inputs"), dict):
            raise ValueError("Invalid receipt")
    except FileNotFoundError:
        return {"status": "missing"}
    except (OSError, ValueError):
        raise DesktopCompatibilityError("The draft recovery record cannot be read. No files were changed.") from None
    return {"status": "pending" if value["inputs"] else "complete"}

def stop_workspace(root, mode, discard_token=None):
    if mode not in {"save", "manual"}:
        raise ValueError("Choose Save and continue, I have saved - continue, or Cancel.")
    servers = _session_servers(root)
    if not servers:
        return {"stopped": True, "had_server": False}
    try:
        tickets = save_before_restart(servers, save=mode == "save", emit=lambda line: None,
                                      discard_token=discard_token if mode == "manual" else None)
    except Exception:
        if not _session_servers(root):
            return {"stopped": True, "had_server": False}
        raise
    try:
        stop_servers(root, servers, tickets=tickets, emit=lambda line: None)
        if _session_servers(root):
            raise DesktopCompatibilityError("JupyterLab is still running. Desktop remains open; retry after checking its window.")
    except Exception:
        for server in servers:
            with contextlib.suppress(Exception):
                _bridge_request(server, "cancel")
        if not _session_servers(root):
            return {"stopped": True, "had_server": True}
        raise
    return {"stopped": True, "had_server": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("gallery-index", "gallery-download", "examples", "check-gallery-import", "home", "status", "open", "open-lab", "create", "stop", "settings", "session-state", "recovery-state", "agent-studies", "agent-study", "agent-context", "agent-notes", "agent-runs", "agent-project", "agent-workflow-preview", "agent-diagnostics", "agent-mcp"))
    parser.add_argument("root", type=Path)
    parser.add_argument("--study")
    parser.add_argument("--study-id")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--include-notes-revision", action="store_true")
    parser.add_argument("--include-project", action="store_true")
    parser.add_argument("--desktop-command")
    parser.add_argument("--title")
    parser.add_argument("--language", choices=("en", "fr"), default="en")
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--no-data-link", action="store_true")
    examples = parser.add_mutually_exclusive_group()
    examples.add_argument("--demo", action="store_true")
    examples.add_argument("--nmr-demo", action="store_true")
    parser.add_argument("--gallery-import", action="store_true")
    parser.add_argument("--recovery")
    parser.add_argument("--port", type=int)
    parser.add_argument("--mode", choices=("save", "manual"))
    parser.add_argument("--discard-token")
    args = parser.parse_args()
    protocol_output = sys.stdout
    try:
        if args.action == "agent-mcp":
            from scpy_installer.connected_agent import serve

            serve(args.root, json.loads(args.desktop_command or "null"))
            return 0
        with contextlib.redirect_stdout(sys.stderr):
            if args.action == "settings":
                from scpy_installer.desktop_settings import execute

                request = json.load(sys.stdin)
                if not isinstance(request, dict):
                    raise ValueError("Choose a supported workspace action")
                result = execute(args.root, request.get("action"), request.get("values"), save_mode=request.get("save_mode"),
                                 emit=lambda line: print(json.dumps({"event": "progress", "text": str(line)}), file=protocol_output, flush=True))
            elif args.action == "agent-studies":
                result = {"studies": [
                    {"name": item["folder"].name, "title": item["title"],
                     "study_id": item["study_id"], "notebook": item["notebook"]}
                    for item in list_studies(args.root, include_identity=True)["studies"]
                ]}
            elif args.action in {"agent-study", "agent-context", "agent-notes", "agent-runs", "agent-project", "agent-workflow-preview"}:
                from scpy_installer.external_agent import StudyContext

                root, _ = read_installation(args.root)
                binding = StudyContext(root / "workspace", args.study, args.study_id)
                if args.action == "agent-context":
                    result = binding.snapshot(include_notes_revision=args.include_notes_revision,
                                              include_project=args.include_project)
                elif args.action == "agent-runs":
                    result = binding.run_history(json.load(sys.stdin))
                elif args.action == "agent-project":
                    result = binding.project_evidence(json.load(sys.stdin))
                elif args.action == "agent-workflow-preview":
                    proposal = json.load(sys.stdin)
                    result = binding.preview_workflow(proposal.get("expected_context_revision"), proposal.get("guides"))
                elif args.action == "agent-notes":
                    result = binding.read_notes(args.offset)
                else:
                    result = binding.notebook_target()
            elif args.action == "agent-diagnostics":
                result = agent_workspace_diagnostics(args.root)
            elif args.action == "session-state":
                result = session_state(args.root)
            elif args.action == "recovery-state":
                result = recovery_state(args.root, args.recovery)
            elif args.action == "gallery-index":
                from scpy_installer.gallery_catalog import catalogue
                result = catalogue()
            elif args.action == "gallery-download":
                from scpy_installer.gallery_catalog import download
                result = download(json.load(sys.stdin))
            elif args.action == "examples":
                result = {"spectrum": demo_spectrum()}
            elif args.action == "check-gallery-import":
                downloaded_gallery_starter(json.load(sys.stdin))
                result = {}
            elif args.action == "home":
                result = workspace_status(args.root, quick=True)
            elif args.action == "status":
                result = workspace_status(args.root)
            elif args.action == "open-lab":
                result = open_study(args.root, port=args.port)
            elif args.action == "open":
                if not args.study:
                    raise ValueError("Choose a study.")
                result = open_study(args.root, args.study, args.port)
            elif args.action == "create":
                if not args.title:
                    raise ValueError("Enter a study title.")
                if args.gallery_import:
                    if args.demo or args.nmr_demo:
                        raise ValueError("Choose one gallery notebook to import.")
                    starter = downloaded_gallery_starter(json.load(sys.stdin))
                elif args.nmr_demo:
                    if args.data_dir:
                        raise ValueError("The NMR example uses its own synthetic data.")
                    starter = add_nmr_material
                else:
                    starter = add_demo_material if args.demo else None
                result = {"study": create_study(args.root, args.title, language=args.language,
                                                data_dir=args.data_dir, link_data=not args.no_data_link,
                                                starter=starter).name}
            else:
                result = stop_workspace(args.root, args.mode, args.discard_token)
        print(json.dumps({"ok": True, "result": result}))
        return 0
    except Exception as exc:
        if args.action == "agent-mcp":
            print(f"External agent: {exc}", file=sys.stderr)
            return 1
        message = str(exc) if isinstance(exc, DesktopCompatibilityError) else "The desktop operation failed. Check this workspace in Manage software or consult logs/jupyter.log."
        if args.action in {"create", "gallery-index", "gallery-download", "check-gallery-import", "agent-studies", "agent-study", "agent-context", "agent-notes", "agent-runs", "agent-project", "agent-workflow-preview"} and isinstance(exc, ValueError):
            message = str(exc)
        from scpy_installer.recovery import RecoveryRequired

        if args.action == "stop" or isinstance(exc, RecoveryRequired) and args.action != "settings":
            from scpy_installer.desktop_diagnostics import settings_error

            message, detail = settings_error(exc)
            print(detail, file=sys.stderr)
        if args.action == "settings":
            from scpy_installer.desktop_diagnostics import settings_error

            message, diagnostic = settings_error(exc)
            print(diagnostic, file=sys.stderr)
        print(json.dumps({"ok": False, "error": message}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
