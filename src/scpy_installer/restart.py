"""Restart only this workspace's local Jupyter servers around an extension change."""

import json
import time
import urllib.error
import urllib.request
from contextlib import suppress
from pathlib import Path

from scpy_installer.core import launch
from scpy_installer.core import read_installation
from scpy_installer.startup import wait_for_jupyter


def _request(server, path, *, shutdown=False):
    url = f"http://127.0.0.1:{server['port']}/api/{path}"
    request = urllib.request.Request(  # noqa: S310
        url, data=b"" if shutdown else None,
        headers={"Authorization": "token " + server["token"]},
        method="POST" if shutdown else "GET",
    )
    with urllib.request.urlopen(request, timeout=2) as response:  # noqa: S310
        return response.status


def running_servers(root):
    root, manifest = read_installation(root)
    if manifest.get("status") != "ready":
        raise ValueError("Choose a ready workspace")
    servers = []
    for path in (root / "config" / "runtime").glob("jpserver-*.json"):
        try:
            info = json.loads(path.read_text(encoding="utf-8"))
            if info.get("hostname") not in {"127.0.0.1", "localhost"}:
                continue
            if Path(info.get("root_dir", "")).resolve() != (root / "workspace").resolve():
                continue
            if not isinstance(info.get("port"), int) or not 1 <= info["port"] <= 65535 or not isinstance(info.get("token", ""), str):
                continue
            server = {"port": info["port"], "token": info.get("token", ""), "runtime": str(path)}
            if not server["token"] and info.get("password"):
                with urllib.request.urlopen(f"http://127.0.0.1:{server['port']}/api", timeout=2) as response:  # noqa: S310
                    if not isinstance(json.load(response).get("version"), str):
                        continue
                server["password"] = True
                servers.append(server)
            elif _request(server, "status") == 200:
                servers.append(server)
        except (OSError, ValueError, urllib.error.URLError):
            continue
    return servers


class StopFailure(RuntimeError):
    def __init__(self, message, stopped):
        super().__init__(message)
        self.stopped = stopped


def stop_servers(root, servers, *, timeout=30, emit=print, tickets=None):
    live = {server["runtime"]: server for server in running_servers(root)}
    stopped = []
    try:
        for requested in servers:
            server = live.get(requested["runtime"])
            if server is None:
                if Path(requested["runtime"]).exists():
                    raise RuntimeError("JupyterLab has a server record but cannot confirm shutdown. No software changes were applied; check its window and retry.")
                continue
            emit("Stopping this workspace's JupyterLab and kernels...")
            if tickets is None:
                _request(server, "shutdown", shutdown=True)
            else:
                receipt = tickets.get(server["port"], {})
                result = _bridge_request(server, "stop", {"ticket": receipt.get("ticket")})
                if not result.get("stopping"):
                    raise RuntimeError("JupyterLab did not confirm the guarded shutdown")
            stopped.append(server)
        deadline = time.monotonic() + timeout
        while any(Path(server["runtime"]).exists() for server in stopped) and time.monotonic() < deadline:
            time.sleep(0.25)
        if any(Path(server["runtime"]).exists() for server in stopped):
            raise TimeoutError("JupyterLab has not finished shutting down. No extension changes were applied; close it and retry.")
    except Exception as exc:
        raise StopFailure(str(exc), stopped) from exc


def _bridge_request(server, action, body=None):
    url = f"http://127.0.0.1:{server['port']}/scpy-installer-save/{action}"
    request = urllib.request.Request(  # noqa: S310
        url, data=json.dumps(body or {}).encode(), method="POST",
        headers={"Authorization": "token " + server["token"], "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=35) as response:  # noqa: S310
            return json.load(response)
    except urllib.error.HTTPError as exc:
        if exc.code == 409:
            details = json.load(exc)
            raise RuntimeError(details.get("message", "JupyterLab could not confirm saving")) from exc
        raise


def save_before_restart(servers, *, emit=print, save=True):
    receipts = []
    try:
        for server in servers:
            if server.get("password") and not server.get("token"):
                raise RuntimeError("JupyterLab uses password authentication. Save your work and shut it down manually before changing configuration.")
            capabilities = _bridge_request(server, "capabilities")
            if capabilities.get("protocol", 0) < 7 or not capabilities.get("guarded_stop") or not capabilities.get("browser_detach") or not capabilities.get("dirty_only") or not capabilities.get("protect_study_data"):
                raise RuntimeError("Save and reopen JupyterLab with the updated installer once to protect linked study data and reconnect chats safely")
            with urllib.request.urlopen(urllib.request.Request(  # noqa: S310
                f"http://127.0.0.1:{server['port']}/api/kernels", headers={"Authorization": "token " + server["token"]}
            ), timeout=2) as response:  # noqa: S310
                if any(kernel.get("execution_state") == "busy" for kernel in json.load(response)):
                    raise RuntimeError("A notebook is still executing. Wait for it to finish before restarting.")
            emit("Saving all open documents in JupyterLab..." if save else "Checking saved documents without requesting a save...")
            result = _bridge_request(server, "save" if save else "prepare-manual")
            if not result.get("saved") or not result.get("ticket"):
                raise RuntimeError("JupyterLab did not confirm that all documents were saved")
            receipts.append((server, result["ticket"], result.get("clients", 0), bool(capabilities.get("desktop"))))
        for server, ticket, _, _ in receipts:
            emit("Preparing browser tabs to reconnect without reusing old chat state...")
            _bridge_request(server, "commit", {"ticket": ticket})
        return {server["port"]: {"clients": count, "ticket": ticket, **({"desktop": True} if desktop else {})} for server, ticket, count, desktop in receipts}
    except Exception as exc:
        for server in servers:
            with suppress(Exception):
                _bridge_request(server, "cancel")
        raise RuntimeError(
            f"Safe restart preparation was not confirmed: {exc}. JupyterLab and extensions were left unchanged. "
            "If this workspace predates the save bridge, save and close JupyterLab once, "
            "then reopen it from the updated installer. Otherwise resolve any save dialog and retry."
        ) from exc


def apply_change(root, operation, servers=(), *, emit=print, no_browser=False, save_mode=None, desktop=False):
    parked = {}
    if servers:
        if save_mode not in {"save", "manual"}:
            raise ValueError("Choose whether to save documents or confirm that you already saved them")
        if save_mode == "save":
            parked = save_before_restart(servers, emit=emit) or {}
        else:
            emit("You confirmed your work is saved. No document save was requested.")
            parked = save_before_restart(servers, emit=emit, save=False) or {}
        if desktop:
            for server in servers:
                parked.setdefault(server["port"], {})["desktop"] = True
        try:
            stop_servers(root, servers, emit=emit, tickets=parked)
        except Exception as exc:
            for server in servers:
                with suppress(Exception):
                    _bridge_request(server, "cancel")
            for server in getattr(exc, "stopped", []):
                deadline = time.monotonic() + 30
                while Path(server["runtime"]).exists() and time.monotonic() < deadline:
                    time.sleep(.25)
                if not Path(server["runtime"]).exists():
                    emit("Reopening an already stopped server after the restart was cancelled...")
                    started = time.time()
                    process = launch(root, no_browser=True, port=server["port"], **({"desktop": True} if parked.get(server["port"], {}).get("desktop") else {}))
                    wait_for_jupyter(root, process, started)
            raise
    emit("Applying extension changes...")
    failure = None
    result = None
    try:
        result = operation()
    except Exception as exc:
        failure = exc
    if servers:
        emit("Starting JupyterLab after the extension changes...")
        try:
            for server in servers:
                started = time.time()
                process = launch(root, no_browser=no_browser or bool(parked.get(server["port"], {}).get("clients")), port=server["port"], **({"desktop": True} if parked.get(server["port"], {}).get("desktop") else {}))
                wait_for_jupyter(root, process, started)
            emit("JupyterLab has restarted. Your open browser tabs will reconnect automatically.")
        except Exception as restart_error:
            if failure:
                raise RuntimeError(f"Extension change failed: {failure}\nJupyterLab restart also failed: {restart_error}") from restart_error
            raise
    if failure:
        raise failure
    return result
