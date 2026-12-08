"""Guide user-initiated sign-in using only this workspace's agent executables."""

import json
import os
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
from scpy_installer.windows_shell import powershell_command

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


def connection_dialog(window, root):
    import queue
    import threading
    import tkinter as tk
    from tkinter import messagebox
    from tkinter import ttk

    agents = connector_state(root)["agents"]
    dialog = tk.Toplevel(window)
    dialog.title("Connect your AI")
    dialog.transient(window)
    dialog.geometry("760x480")
    frame = ttk.Frame(dialog, padding=24)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Connect your AI", style="Title.TLabel").pack(anchor="w")
    ttk.Label(frame, text="1. Install a connector   2. Sign in   3. Try it in Jupyter Chat", wraplength=680).pack(anchor="w", pady=12)
    if not agents:
        ttk.Label(frame, text="No AI connector is installed. Close this window and use Install AI connectors...", wraplength=680).pack(anchor="w")
        ttk.Button(frame, text="Close", command=dialog.destroy).pack(anchor="e", pady=20)
        return dialog
    ttk.Label(frame, text="Choose an installed agent").pack(anchor="w", pady=(0, 4))
    selected = tk.StringVar(value=agents[0])
    picker = ttk.Combobox(frame, textvariable=selected, values=agents, state="readonly")
    picker.pack(anchor="w")
    guidance = tk.StringVar()
    status = tk.StringVar(value="Installed. Sign-in has not been checked by this installer.")
    ttk.Label(frame, textvariable=guidance, wraplength=680).pack(anchor="w", pady=12)
    ttk.Label(frame, textvariable=status, wraplength=680, style="Status.TLabel").pack(anchor="w", pady=8)
    command = tk.StringVar()
    field = ttk.Entry(frame, textvariable=command, state="readonly")
    field.pack(fill="x", pady=8)
    ttk.Label(frame, text="If no terminal opens, copy this command into a JupyterLab terminal (PowerShell on Windows).\n"
              "After signing in, select the agent in Jupyter Chat and send a short test message.\n"
              "A real message may use your provider quota. Local check sends no model request.",
              wraplength=680, style="Secondary.TLabel").pack(anchor="w", pady=8)
    messages = queue.Queue()
    busy = False

    def refresh(event=None):
        guidance.set(GUIDANCE[selected.get()])
        parts = login_command(root, selected.get())
        command.set(powershell_command(parts) if os.name == "nt" else shlex.join(parts))
        status.set("Installed. Sign-in has not been checked by this installer.")

    def sign_in():
        try:
            start_login(root, selected.get())
            status.set("Sign-in terminal opened. Complete it there, then try the agent in Jupyter Chat.")
        except Exception as exc:
            messagebox.showerror("Sign in", str(exc), parent=dialog)

    def check():
        nonlocal busy
        if busy:
            return
        busy = True
        agent = selected.get()
        checker.configure(state="disabled")
        picker.configure(state="disabled")
        status.set("Checking the local connector...")

        def worker():
            try:
                messages.put(check_connector(root, agent))
            except Exception:
                messages.put("The local check failed or timed out. Use the sign-in terminal to diagnose it.")
        threading.Thread(target=worker, daemon=True).start()

    def drain():
        nonlocal busy
        if not dialog.winfo_exists():
            return
        try:
            status.set(messages.get_nowait())
            busy = False
            checker.configure(state="normal")
            picker.configure(state="readonly")
        except queue.Empty:
            pass
        dialog.after(100, drain)

    actions = ttk.Frame(frame)
    actions.pack(fill="x", pady=12)
    ttk.Button(actions, text="Sign in...", command=sign_in).pack(side="left")
    checker = ttk.Button(actions, text="Check local connector", command=check)
    checker.pack(side="left", padx=10)
    ttk.Button(actions, text="Copy command", command=lambda: (dialog.clipboard_clear(), dialog.clipboard_append(command.get()))).pack(side="left")
    ttk.Button(actions, text="Close", command=dialog.destroy).pack(side="right")
    picker.bind("<<ComboboxSelected>>", refresh)
    refresh()
    dialog.after(100, drain)
    dialog.wait_visibility()
    dialog.grab_set()
    return dialog
