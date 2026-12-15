"""Restart only this workspace's local Jupyter servers around an extension change."""

import base64
import json
import os
import re
import subprocess
import sys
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


def _windows_workspace_python(root):
    # A venv redirector can start the base interpreter. Check both the image
    # path and the launcher/kernel arguments without logging process details.
    script = r"""
$ErrorActionPreference = 'Stop'
$root = $env:SCPY_RECOVERY_ROOT.TrimEnd([char]92)
$prefix = [regex]::Escape($root)
$python = Get-CimInstance Win32_Process -Filter "Name LIKE 'python%.exe'"
foreach ($process in $python) {
    $image = '^' + $prefix + '\\env\\Scripts\\python[^\\]*[.]exe$'
    $argument = '(?:^|[\s\x22=])' + $prefix + '\\(?:start[.]py|workspace|config\\runtime\\kernel-[^\\]+[.]json)(?:$|[\s\x22])'
    if ($process.ExecutablePath -match $image -or $process.CommandLine -match $argument) {
        Write-Output 'busy'
        exit 0
    }
}
Write-Output 'clear'
"""
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
            env={**os.environ, "SCPY_RECOVERY_ROOT": str(root)}, capture_output=True,
            text=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW, check=True,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        # Keep process arguments out of diagnostics, even if the command fails.
        code = getattr(exc, "returncode", getattr(exc, "winerror", None))
        detail = f"{type(exc).__name__}, code {code}" if code is not None else type(exc).__name__
        raise RuntimeError(
            f"Could not verify workspace Python shutdown ({detail}). "
            "Close this workspace and check Windows process access before retrying."
        ) from None
    if result.stdout.strip() not in {"busy", "clear"}:
        raise RuntimeError("Could not verify workspace Python shutdown. Close this workspace and retry.")
    return result.stdout.strip() == "busy"


def _relative_workspace_launcher(root, pids):
    # macOS can display only the base interpreter and a relative start.py
    # after a venv redirector execs Python. Resolve the launch directory.
    if not pids:
        return False
    if sys.platform == "darwin":
        report = subprocess.run(
            ["/usr/sbin/lsof", "-a", "-p", ",".join(pids), "-d", "cwd", "-Fn"],
            capture_output=True, encoding="utf-8", errors="surrogateescape",
            timeout=5, check=False,
        )
        if report.returncode not in {0, 1} or report.stderr.strip():
            raise OSError("Could not read the launcher working directory")
        pid = None
        directories = {}
        for line in report.stdout.splitlines():
            if line.startswith("p"):
                pid = line[1:]
            elif pid is not None and line.startswith("n"):
                directories[pid] = Path(line[1:])
    else:
        directories = {}
        for pid in pids:
            try:
                directories[pid] = Path(os.readlink(f"/proc/{pid}/cwd"))
            except FileNotFoundError:
                continue
    for pid in pids:
        if pid in directories:
            if directories[pid].resolve() == root:
                return True
            continue
        try:
            os.kill(int(pid), 0)  # POSIX signal zero only checks for existence.
        except ProcessLookupError:
            continue
        raise OSError("Could not identify the working directory of a running launcher")
    return False


def _posix_workspace_python(root):
    # A launcher may already have read start.py, but may not yet have
    # published a Jupyter server record. Its interpreter or arguments
    # identify the workspace before that record exists.
    try:
        table = subprocess.run(
            ["/bin/ps", "-axww", "-o", "uid=", "-o", "pid=", "-o", "args="],
            capture_output=True, encoding="utf-8", errors="surrogateescape",
            timeout=5, check=True,
        ).stdout
        prefix = re.escape(str(root))
        interpreter = re.compile(r"(?:^|/)python[0-9.]*(?:\s|$)", re.IGNORECASE)
        workspace = re.compile(
            r"""(?:^|[\s"'=])""" + prefix
            + r"""/(?:env/bin/python[0-9.]*|start[.]py|workspace|config/runtime/kernel-[^/]+[.]json)(?:$|[\s"'])"""
        )
        relative_start = re.compile(r"""(?:^|[\s"'])(?:[.]/)?start[.]py(?:$|[\s"'])""")
        relative_pids = []
        for line in table.splitlines():
            fields = line.split(maxsplit=2)
            if len(fields) != 3:
                continue
            uid, pid, command = fields
            if pid == str(os.getpid()) or not interpreter.search(command):
                continue
            if workspace.search(command):
                return True
            if uid == str(os.getuid()) and relative_start.search(command):
                relative_pids.append(pid)
        return _relative_workspace_launcher(root, relative_pids)
    except (OSError, RuntimeError, subprocess.SubprocessError):
        raise RuntimeError("Could not verify workspace Python shutdown. Close this workspace and check process access before retrying.") from None


def wait_for_workspace_python(root, *, timeout=10):
    active = _windows_workspace_python if os.name == "nt" else _posix_workspace_python
    deadline = time.monotonic() + timeout
    while active(root):
        if time.monotonic() >= deadline:
            raise TimeoutError("Workspace Python is still running. Close this workspace's JupyterLab and kernels before retrying.")
        time.sleep(0.25)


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
        wait_for_workspace_python(root)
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


def save_before_restart(servers, *, emit=print, save=True, discard_token=None):
    receipts = []
    try:
        for server in servers:
            if server.get("password") and not server.get("token"):
                raise RuntimeError("JupyterLab uses password authentication. Save your work and shut it down manually before changing configuration.")
            capabilities = _bridge_request(server, "capabilities")
            if capabilities.get("protocol", 0) < 7 or not capabilities.get("guarded_stop") or not capabilities.get("browser_detach") or not capabilities.get("dirty_only") or not capabilities.get("protect_study_data"):
                raise RuntimeError("Save and reopen JupyterLab with the updated installer once to protect linked study data and reconnect notebooks safely")
            with urllib.request.urlopen(urllib.request.Request(  # noqa: S310
                f"http://127.0.0.1:{server['port']}/api/kernels", headers={"Authorization": "token " + server["token"]}
            ), timeout=2) as response:  # noqa: S310
                if any(kernel.get("execution_state") == "busy" for kernel in json.load(response)):
                    raise RuntimeError("A notebook is still executing. Wait for it to finish before restarting.")
            emit("Saving all open documents in JupyterLab..." if save else "Checking saved documents without requesting a save...")
            if discard_token and not save:
                result = _bridge_request(server, "prepare-manual", {"discard_token": discard_token})
            else:
                result = _bridge_request(server, "save" if save else "prepare-manual")
            if not result.get("saved") or not result.get("ticket"):
                raise RuntimeError("JupyterLab did not confirm that all documents were saved")
            receipts.append((server, result["ticket"], result.get("clients", 0), bool(capabilities.get("desktop"))))
        for server, ticket, _, _ in receipts:
            emit("Preparing browser tabs to reconnect after restart...")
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
    from scpy_installer.recovery import RecoveryRequired, _note, report_progress

    def progress(message):
        report_progress(emit, message)

    parked = {}
    if servers:
        if save_mode not in {"save", "manual"}:
            raise ValueError("Choose whether to save documents or confirm that you already saved them")
        if save_mode == "save":
            parked = save_before_restart(servers, emit=progress) or {}
        else:
            progress("You confirmed your work is saved. No document save was requested.")
            parked = save_before_restart(servers, emit=progress, save=False) or {}
        if desktop:
            for server in servers:
                parked.setdefault(server["port"], {})["desktop"] = True
        try:
            stop_servers(root, servers, emit=progress, tickets=parked)
        except Exception as exc:
            for server in servers:
                with suppress(Exception):
                    _bridge_request(server, "cancel")
            for server in getattr(exc, "stopped", []):
                try:
                    deadline = time.monotonic() + 30
                    while Path(server["runtime"]).exists() and time.monotonic() < deadline:
                        time.sleep(.25)
                    if not Path(server["runtime"]).exists():
                        # The workspace can still have other servers. This
                        # branch only reopens a server and changes no packages.
                        progress("Reopening an already stopped server after the restart was cancelled...")
                        started = time.time()
                        process = launch(root, no_browser=True, port=server["port"], **({"desktop": True} if parked.get(server["port"], {}).get("desktop") else {}))
                        wait_for_jupyter(root, process, started)
                except Exception as reopen_error:
                    _note(exc, reopen_error)
            raise
    progress("Applying extension changes...")
    failure = None
    result = None
    try:
        result = operation()
    except Exception as exc:
        failure = exc
    if isinstance(failure, RecoveryRequired):
        raise failure
    if servers:
        progress("Starting JupyterLab after the extension changes...")
        try:
            for server in servers:
                started = time.time()
                process = launch(root, no_browser=no_browser or bool(parked.get(server["port"], {}).get("clients")), port=server["port"], **({"desktop": True} if parked.get(server["port"], {}).get("desktop") else {}))
                wait_for_jupyter(root, process, started)
            progress("JupyterLab has restarted. Your open browser tabs will reconnect automatically.")
        except Exception as restart_error:
            if failure:
                _note(failure, restart_error)
                raise failure
            raise
    if failure:
        raise failure
    return result
