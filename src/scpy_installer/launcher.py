"""Installed launcher, executed with the workspace's private Python."""

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from tempfile import TemporaryDirectory
from pathlib import Path


WORKSPACE_OPERATION_LOCK = ".connectors-install.lock"
SOFTWARE_RECOVERY_JOURNAL = "recovery.json"
CONTROLLER_STARTUP = "SCPY_CONTROLLER_STARTUP"


def workspace_environment(root, base=None):
    env = dict(os.environ if base is None else base)
    for key in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "CONDA_PREFIX"):
        env.pop(key, None)
    paths = {
        "JUPYTER_CONFIG_DIR": root / "config" / "jupyter",
        "JUPYTER_DATA_DIR": root / "config" / "jupyter-data",
        "JUPYTER_RUNTIME_DIR": root / "config" / "runtime",
        "IPYTHONDIR": root / "config" / "ipython",
        "SCP_CONFIG_HOME": root / "config" / "spectrochempy",
        "MPLCONFIGDIR": root / "config" / "matplotlib",
    }
    for key, path in paths.items():
        path.mkdir(parents=True, exist_ok=True)
        env[key] = str(path)
    bin_path = root / "env" / ("Scripts" if os.name == "nt" else "bin")
    env["PATH"] = os.pathsep.join((str(bin_path), env.get("PATH", "")))
    env["JUPYTER_PATH"] = str(root / "env" / "share" / "jupyter")
    env["PYTHONNOUSERSITE"] = "1"
    env["PYTHONUTF8"] = "1"
    env["JUPYTER_PLATFORM_DIRS"] = "1"
    return env


def retire_managed_chat(root, configuration, env):
    """Overlay settings for legacy AI workspaces without changing user config."""
    marker = root / ".spectrochempy-workspace.json"
    if not marker.is_file() or json.loads(marker.read_text(encoding="utf-8")).get("ai") is not True:
        return
    server_modules = (
        "jupyter_ai", "jupyter_ai_acp_client", "jupyter_ai_chat_commands",
        "jupyter_ai_jupyternaut", "jupyter_ai_litellm", "jupyter_ai_persona_manager",
        "jupyter_ai_router", "jupyter_ai_tools", "jupyterlab_chat",
    )
    lab_packages = (
        "@jupyter-ai/acp-client", "@jupyter-ai/chat-commands", "@jupyter-ai/core",
        "@jupyter-ai/jupyternaut", "@jupyter-ai/persona-manager", "@jupyter-ai/router",
        "jupyter-ai", "jupyterlab-chat-extension",
    )
    page = configuration / "labconfig"
    page.mkdir()
    (page / "page_config.json").write_text(
        json.dumps({"disabledExtensions": dict.fromkeys(lab_packages, True)}), encoding="utf-8"
    )
    existing = root / "config" / "jupyter" / "jupyter_server_config.py"
    wrapper = configuration / "assistant_server_config.py"
    # Apply the retired extension overrides after the existing explicit config.
    wrapper.write_text(
        "import os\n"
        "from traitlets.config.loader import ConfigFileNotFound, JSONFileConfigLoader\n"
        f"load_subconfig({existing.name!r}, {str(existing.parent)!r})\n"
        "try:\n"
        f"    c.merge(JSONFileConfigLoader({existing.with_suffix('.json').name!r}, {str(existing.parent)!r}).load_config())\n"
        "except ConfigFileNotFound:\n"
        "    pass\n"
        f"c.ServerApp.jpserver_extensions.update({dict.fromkeys(server_modules, False)!r})\n"
        "os.environ['SCPY_MANAGED_CHAT_RETIRED'] = '1'\n",
        encoding="utf-8",
    )
    extra_config = env.get("JUPYTER_CONFIG_PATH")
    env["JUPYTER_CONFIG_PATH"] = os.pathsep.join(filter(None, (str(configuration), extra_config)))
    return wrapper



def python_path(root):
    if sys.platform == "win32":
        return root / "env" / "Scripts" / "python.exe"
    return root / "env" / "bin" / "python"


def wait_for_jupyter(root, process, started, *, timeout=120):
    root = Path(root)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("JupyterLab stopped during startup. See logs/jupyter.log.")
        for path in (root / "config" / "runtime").glob("jpserver-*.json"):
            try:
                if path.stat().st_mtime < started:
                    continue
                info = json.loads(path.read_text(encoding="utf-8"))
                if Path(info.get("root_dir", "")).resolve() != (root / "workspace").resolve():
                    continue
                if info.get("hostname") not in {"127.0.0.1", "localhost"} or not isinstance(info.get("port"), int):
                    continue
                password_only = info.get("password") and not info.get("token")
                url = f"http://127.0.0.1:{info['port']}/api" + ("" if password_only else "/status")
                request = urllib.request.Request(url, headers={"Authorization": "token " + info.get("token", "")})  # noqa: S310
                with urllib.request.urlopen(request, timeout=1) as response:  # noqa: S310
                    if response.status == 200:
                        if password_only and not isinstance(json.load(response).get("version"), str):
                            continue
                        return f"http://127.0.0.1:{info['port']}/lab"
            except (OSError, ValueError, urllib.error.URLError):
                continue
        time.sleep(0.25)
    raise TimeoutError("JupyterLab is still starting. See logs/jupyter.log; it has been left running.")


# start.py is also called directly by installed shortcuts. It cannot depend on
# controller modules or assume that a Controller process already has the lock.
def _startup_lock(root, *, wait):
    lock = root / WORKSPACE_OPERATION_LOCK
    deadline = time.monotonic() + (5 if wait else 0)
    while True:
        try:
            lock.mkdir()
            return lock
        except FileExistsError:
            if (lock / SOFTWARE_RECOVERY_JOURNAL).exists():
                raise RuntimeError(
                    "Software recovery is incomplete. Keep the backups and contact support before reopening this workspace."
                ) from None
            if time.monotonic() >= deadline:
                raise RuntimeError("Another workspace operation is already running. Retry after it finishes.") from None
            time.sleep(0.05)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=8888)
    parser.add_argument("--desktop", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    try:
        lock = _startup_lock(root, wait=os.environ.pop(CONTROLLER_STARTUP, None) == "1")
    except (OSError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return _run_workspace(root, args, lock)


def _wait_for_startup(root, process, started):
    warned = False
    while process.poll() is None:
        try:
            wait_for_jupyter(root, process, started)
        except TimeoutError as exc:
            if not warned:
                print(str(exc), file=sys.stderr)
                warned = True
        except RuntimeError as exc:
            print(str(exc), file=sys.stderr)
            return False
        else:
            return True
    return False


def _release_startup_lock(lock):
    for attempt in range(5):
        try:
            lock.rmdir()
            return
        except OSError as exc:
            if getattr(exc, "winerror", None) not in {32, 33} or attempt == 4:
                raise
            time.sleep(0.05 * 2**attempt)


def _run_workspace(root, args, lock):
    process = None
    release_attempted = False
    try:
        env = workspace_environment(root)
        if args.check:
            command = [str(python_path(root)), str(root / "check.py")]
        else:
            welcome = "Welcome.ipynb" if (root / "workspace" / "Welcome.ipynb").exists() else "Bienvenue.ipynb"
            command = [
                str(python_path(root)), "-m", "jupyterlab",
                "--config", str(root / "config" / "jupyter" / "jupyter_server_config.py"),
                f"--ServerApp.root_dir={root / 'workspace'}",
                f"--ServerApp.default_url=/lab/tree/{welcome}",
                f"--ServerApp.port={args.port}",
            ]
            if args.no_browser:
                command.append("--no-browser")
            if args.desktop:
                command.append("--LabApp.expose_app_in_browser=True")
        env.pop("SCPY_MANAGED_CHAT_RETIRED", None)
        with TemporaryDirectory(prefix="assistant-jupyter-", dir=env["JUPYTER_RUNTIME_DIR"]) as configuration:
            if not args.check:
                override = retire_managed_chat(root, Path(configuration), env)
                if override is not None:
                    command[command.index("--config") + 1] = str(override)
            started = time.time()
            process = subprocess.Popen(command, env=env, cwd=root / "workspace")
            if not args.check and _wait_for_startup(root, process, started):
                # If interrupted after rmdir, never attempt to delete a new
                # lock acquired by a different workspace operation.
                release_attempted = True
                try:
                    _release_startup_lock(lock)
                except OSError:
                    print("Could not release the workspace startup lock. Keep the workspace files and contact support.", file=sys.stderr)
            return process.wait()
    finally:
        # An interrupted launcher can leave a live server. Keep the lock in
        # that case so recovery cannot enter before a server is discoverable.
        if not release_attempted and (process is None or process.poll() is not None):
            _release_startup_lock(lock)


if __name__ == "__main__":
    sys.exit(main())
