"""Guide user-initiated sign-in using only this workspace's agent executables."""

import json
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from scpy_installer.connectors import AGENTS
from scpy_installer.core import read_installation
from scpy_installer.launcher import connector_command
from scpy_installer.launcher import python_path
from scpy_installer.launcher import workspace_environment
from scpy_installer.management import connector_state

GUIDANCE = {
    "codex": "Sign in with the ChatGPT account or API configuration supported by Codex. Follow the browser or terminal instructions.",
    "claude": "Sign in using the account or provider configuration supported by Claude Code. Follow the terminal instructions.",
    "mistral": "Complete Mistral Vibe setup in the terminal. Provider credentials are entered there, never in the installer.",
    "opencode": "Choose your provider in the OpenCode terminal and complete its authentication instructions.",
}


def login_command(root, agent):
    root, _ = read_installation(root)
    if agent not in AGENTS or agent not in connector_state(root)["agents"]:
        raise ValueError("Install this connector before signing in")
    return [str(python_path(root)), str(root / "start.py"), "--agent-login", agent]


def terminal_command(command, *, system=None, which=shutil.which):
    system = system or sys.platform
    if system == "win32":
        return command, {"creationflags": subprocess.CREATE_NEW_CONSOLE}
    if system == "darwin":
        script = "tell application \"Terminal\" to do script " + json.dumps(shlex.join(command), ensure_ascii=False)
        return ["osascript", "-e", script], {}
    for name, flag in (("x-terminal-emulator", "-e"), ("gnome-terminal", "--"), ("konsole", "-e"), ("xfce4-terminal", "-x")):
        terminal = which(name)
        if terminal:
            return [terminal, flag, *command], {}
    raise RuntimeError("No supported terminal was found. Open a JupyterLab terminal and use the command shown here.")


def start_login(root, agent):
    command, options = terminal_command(login_command(root, agent))
    return subprocess.Popen(command, cwd=root / "workspace", env=workspace_environment(root), **options)


def check_connector(root, agent):
    """Check local executable availability, without provider requests or model calls."""
    login_command(root, agent)
    env = workspace_environment(root)
    names = {"codex": "codex", "claude": "claude", "mistral": "vibe", "opencode": "opencode"}
    executable = shutil.which(names[agent], path=env["PATH"])
    if not executable or not Path(executable).absolute().is_relative_to(root / "connectors"):
        return "Connector executable is missing. Reinstall this connector."
    # Never retain CLI output, which could contain account details.
    result = subprocess.run(connector_command([executable, "--version"], env), env=env, cwd=root / "workspace", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, check=False)
    if result.returncode:
        return "The local connector failed its check. Reinstall it or inspect the agent in a terminal."
    return "Local connector is ready. Account access is not verified: complete sign-in, then send a message in Jupyter Chat."
