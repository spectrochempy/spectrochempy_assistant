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
from scpy_installer.desktop_examples import add_demo_material, demo_spectrum, downloaded_gallery_starter
from scpy_installer.management import inspect_extensions
from scpy_installer.restart import _bridge_request, running_servers, save_before_restart, stop_servers
from scpy_installer.startup import wait_for_jupyter
from scpy_installer.studies import create_study, list_studies, read_study
from scpy_installer.study_files import study_documents


def workspace_status(root):
    root, manifest = read_installation(root)
    result = {"root": str(root), "status": manifest.get("status"), "studies": [], "versions": []}
    if result["status"] != "ready":
        return result
    result["studies"] = [
        {"name": item["folder"].name, "title": item["title"]}
        for item in list_studies(root)["studies"]
    ]
    try:
        inventory = inspect_extensions(root, emit=lambda line: None)
        wanted = {"spectrochempy", "jupyterlab"} | {item["id"] for item in inventory["plugins"]}
        result["versions"] = [item for item in inventory["packages"] if item["name"] in wanted]
    except Exception:
        result["inventory_error"] = "Installed versions are unavailable. Open Manage software to inspect this workspace."
    return result


def open_study(root, name=None, port=None):
    root, _ = read_installation(root)
    folder = read_study(root, root / "workspace" / "studies" / name) if name else None
    servers = running_servers(root)
    if len(servers) > 1:
        raise ValueError("Several servers use this workspace. Keep one server before opening it in Desktop.")
    if not servers:
        started = time.time()
        process = launch(root, no_browser=True, port=port, desktop=True)
        wait_for_jupyter(root, process, started)
        servers = running_servers(root)
    if len(servers) != 1:
        raise RuntimeError("A unique local JupyterLab connection could not be found. See logs/jupyter.log.")
    server = servers[0]
    try:
        desktop = _bridge_request(server, "capabilities").get("desktop")
    except RuntimeError:
        desktop = False
    if not desktop:
        raise DesktopCompatibilityError("This workspace is running without Desktop support. Save your work and close JupyterLab, then reopen the study here. No server or kernel was restarted.")
    if port is not None and server["port"] != port:
        raise RuntimeError("The previous workspace port is unavailable. The server was left running; reopen it from the configurator.")
    notebook = (folder / study_documents(folder)["notebook"]).relative_to(root / "workspace").as_posix() if folder else None
    return {
        "url": f"http://127.0.0.1:{server['port']}/lab?" + urlencode({"token": server["token"]}),
        "notebook": notebook,
        "root": str(root),
        "port": server["port"],
        "study": folder.name if folder else None,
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

def stop_workspace(root, mode):
    if mode not in {"save", "manual"}:
        raise ValueError("Choose Save and continue, I have saved - continue, or Cancel.")
    servers = _session_servers(root)
    if not servers:
        return {"stopped": True, "had_server": False}
    try:
        tickets = save_before_restart(servers, save=mode == "save", emit=lambda line: None)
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
    parser.add_argument("action", choices=("examples", "check-gallery-import", "status", "open", "open-lab", "create", "stop", "manage", "settings", "session-state", "recovery-state", "external-agents", "open-agent", "agent-session", "agent-mcp"))
    parser.add_argument("root", type=Path)
    parser.add_argument("--study")
    parser.add_argument("--study-id")
    parser.add_argument("--agent", choices=("codex", "claude"))
    parser.add_argument("--title")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--gallery-import", action="store_true")
    parser.add_argument("--recovery")
    parser.add_argument("--port", type=int)
    parser.add_argument("--mode", choices=("save", "manual"))
    args = parser.parse_args()
    protocol_output = sys.stdout
    try:
        if args.action in {"agent-session", "agent-mcp"}:
            from scpy_installer.external_agent import StudyContext, run_agent, serve

            root, _ = read_installation(args.root)
            if not args.study_id:
                raise ValueError("Open the agent from a selected study.")
            binding = StudyContext(root / "workspace", args.study, args.study_id)
            if args.action == "agent-session":
                return run_agent(root, binding, args.agent)
            serve(binding)
            return 0
        with contextlib.redirect_stdout(sys.stderr):
            if args.action == "settings":
                from scpy_installer.desktop_settings import execute

                request = json.load(sys.stdin)
                if not isinstance(request, dict):
                    raise ValueError("Choose a supported workspace action")
                result = execute(args.root, request.get("action"), request.get("values"), save_mode=request.get("save_mode"),
                                 emit=lambda line: print(json.dumps({"event": "progress", "text": str(line)}), file=protocol_output, flush=True))
            elif args.action == "manage":
                from scpy_installer.app import graphical

                graphical(initial_root=args.root, desktop=True, on_ready=lambda: print(json.dumps({"event": "ready"}), file=protocol_output, flush=True))
                result = {}
            elif args.action in {"external-agents", "open-agent"}:
                from scpy_installer.external_agent import AGENTS, StudyContext, external_agents, start_agent

                root, _ = read_installation(args.root)
                binding = StudyContext(root / "workspace", args.study, args.study_id)
                if args.action == "external-agents":
                    result = {"agents": [{"id": name, "label": AGENTS[name]} for name in external_agents(root)],
                              "study_id": binding.identity}
                else:
                    if not args.study_id:
                        raise ValueError("Select the study again before opening an agent.")
                    start_agent(root, binding, args.agent)
                    result = {"message": f"{AGENTS[args.agent]} terminal opened for this study."}
            elif args.action == "session-state":
                result = session_state(args.root)
            elif args.action == "recovery-state":
                result = recovery_state(args.root, args.recovery)
            elif args.action == "examples":
                result = {"spectrum": demo_spectrum()}
            elif args.action == "check-gallery-import":
                downloaded_gallery_starter(json.load(sys.stdin))
                result = {}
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
                    if args.demo:
                        raise ValueError("Choose one gallery notebook to import.")
                    starter = downloaded_gallery_starter(json.load(sys.stdin))
                else:
                    starter = add_demo_material if args.demo else None
                result = {"study": create_study(args.root, args.title, language="en", starter=starter).name}
            else:
                result = stop_workspace(args.root, args.mode)
        print(json.dumps({"ok": True, "result": result}))
        return 0
    except Exception as exc:
        if args.action in {"agent-session", "agent-mcp"}:
            print(f"External agent: {exc}", file=sys.stderr)
            return 1
        if args.action == "manage":
            print(f"Software manager: {type(exc).__name__}: {exc}", file=sys.stderr)
        message = str(exc) if isinstance(exc, DesktopCompatibilityError) else "The desktop operation failed. Check this workspace in Manage software or consult logs/jupyter.log."
        if args.action in {"create", "check-gallery-import", "external-agents", "open-agent"} and isinstance(exc, ValueError):
            message = str(exc)
        if args.action == "stop":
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
