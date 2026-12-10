"""Installed launcher, executed with the workspace's private Python."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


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
    agent_paths = [
        root / "connectors" / "bin",
        root / "connectors" / "node" / ("" if os.name == "nt" else "bin"),
        root / "connectors" / "npm" / "node_modules" / ".bin",
        root / "connectors" / "mistral-env" / ("Scripts" if os.name == "nt" else "bin"),
        root / "env" / ("Scripts" if os.name == "nt" else "bin"),
    ]
    env["PATH"] = os.pathsep.join([str(path) for path in agent_paths if path.is_dir()] + [env.get("PATH", "")])
    env["JUPYTER_PATH"] = str(root / "env" / "share" / "jupyter")
    env["PYTHONNOUSERSITE"] = "1"
    env["PYTHONUTF8"] = "1"
    env["JUPYTER_PLATFORM_DIRS"] = "1"
    return env


def python_path(root):
    if sys.platform == "win32":
        return root / "env" / "Scripts" / "python.exe"
    return root / "env" / "bin" / "python"


def connector_command(arguments, env, *, system=None):
    """Use explicit cmd syntax for batch entry points, keeping paths out of source."""
    if (system or sys.platform) != "win32" or Path(arguments[0]).suffix.lower() not in {".cmd", ".bat"}:
        return arguments
    placeholders = []
    for index, value in enumerate(arguments):
        value = str(value)
        if any(character in value for character in ('"', "\r", "\n", "\0")):
            raise ValueError("Unsupported quote or control character in a batch connector argument")
        key = f"SCP_CONNECTOR_ARG_{index}"
        env[key] = value
        placeholders.append(f'"%{key}%"')
    prefix = subprocess.list2cmdline([env.get("COMSPEC", "cmd.exe"), "/d", "/v:off", "/s", "/c"])
    return prefix + ' "' + " ".join(placeholders) + '"'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=8888)
    parser.add_argument("--desktop", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--agent-login", choices=("codex", "claude", "mistral", "opencode"))
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    env = workspace_environment(root)
    if args.agent_login:
        state = json.loads((root / "connectors" / "state.json").read_text(encoding="utf-8"))
        if args.agent_login not in state.get("agents", []):
            parser.error("This connector is not installed in this workspace")
        logins = {
            "codex": ["codex", "login"],
            "claude": ["claude", "auth", "login"],
            "mistral": ["vibe", "--setup"],
            "opencode": ["opencode", "auth", "login"],
        }
        command = logins[args.agent_login]
        executable = shutil.which(command[0], path=env["PATH"])
        if not executable or not Path(executable).absolute().is_relative_to(root / "connectors"):
            parser.error("Private agent command not found; configure the connector again")
        command = [executable, *command[1:]]
    elif args.check:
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
    result = subprocess.run(connector_command(command, env), env=env, cwd=root / "workspace", check=False)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
