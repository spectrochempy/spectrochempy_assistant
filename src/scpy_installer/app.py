"""Graphical and command-line entry points for the installer prototype."""

import argparse
import json
import queue
import sys
import threading
import time
from pathlib import Path

from scpy_installer.branding import hero
from scpy_installer.branding import window_icon
from scpy_installer.connection import connection_dialog
from scpy_installer.jupyter_connection import jupyter_connection_dialog
from scpy_installer.connectors import AGENTS
from scpy_installer.core import Installer
from scpy_installer.core import configure_existing
from scpy_installer.core import default_root
from scpy_installer.core import launch
from scpy_installer.core import read_installation
from scpy_installer.core import uninstall
from scpy_installer.management import inspect_extensions
from scpy_installer.management import manage_extension
from scpy_installer.management_dialog import management_dialog
from scpy_installer.management_dialog import startup_dialog
from scpy_installer.plugin_dialog import plugin_dialog
from scpy_installer.preferences import read_preferences, save_preferences
from scpy_installer.preferences_dialog import preferences_dialog
from scpy_installer.scientific_dialog import scientific_dialog as scientific_software_dialog
from scpy_installer.scientific_updates import check_updates, policies, save_automatic_updates, startup_selection, update_scientific, workspace_summary
from scpy_installer.plugins import OFFICIAL
from scpy_installer.plugins import install_plugins
from scpy_installer.recovery import list_snapshots
from scpy_installer.recovery import restore_snapshot
from scpy_installer.recovery_dialog import recovery_dialog
from scpy_installer.restart import apply_change
from scpy_installer.restart import running_servers
from scpy_installer.restart_dialog import restart_choice_dialog
from scpy_installer.startup import wait_for_jupyter
from scpy_installer.studies import create_study
from scpy_installer.studies import open_study
from scpy_installer.study_dialog import study_dialog
from scpy_installer.study_picker import study_picker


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


def configure_fonts(window, font):
    available = {name.casefold(): name for name in font.families(window)}
    default = font.nametofont("TkDefaultFont", root=window)
    family = next(
        (available[name.casefold()] for name in ("Segoe UI", "SF Pro Text", "Noto Sans", "DejaVu Sans", "Liberation Sans", "Helvetica") if name.casefold() in available),
        default.actual("family"),
    )
    body = font.Font(root=window, family=family, size=11)
    secondary = body.copy()
    secondary.configure(size=10)
    status = body.copy()
    status.configure(weight="bold")
    title = body.copy()
    title.configure(size=20, weight="bold")
    action = body.copy()
    action.configure(size=12, weight="bold")
    fixed = font.nametofont("TkFixedFont", root=window)
    mono = next(
        (available[name.casefold()] for name in ("Cascadia Mono", "Menlo", "DejaVu Sans Mono", "Liberation Mono", "Courier") if name.casefold() in available),
        fixed.actual("family"),
    )
    log = font.Font(root=window, family=mono, size=10)
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont", "TkTooltipFont"):
        font.nametofont(name, root=window).configure(family=family, size=11)
    window.option_add("*Font", body)
    return {"body": body, "secondary": secondary, "status": status, "title": title, "action": action, "log": log}


def connector_dialog(window, root, manifest, on_install):
    import tkinter as tk
    from tkinter import ttk

    dialog = tk.Toplevel(window)
    dialog.title("Install AI connectors")
    dialog.transient(window)
    dialog.resizable(False, False)
    content = ttk.Frame(dialog, padding=24)
    content.pack(fill="both", expand=True)
    ttk.Label(content, text="Choose your AI connectors", style="Title.TLabel").pack(anchor="w")
    ttk.Label(content, text=f"Workspace: {root}", wraplength=560).pack(anchor="w", pady=(10, 16))
    ttk.Label(
        content, text="Select one or more agents to use in Jupyter Chat.\n"
        "You will connect your accounts after installation.", wraplength=560,
    ).pack(anchor="w", pady=(0, 14))
    installed = set(manifest.get("connectors", []))
    descriptions = {
        "codex": "Use your ChatGPT account or your Codex API configuration.",
        "claude": "Connect your Claude Code account.",
        "mistral": "Connect Mistral Vibe to your Mistral account.",
        "opencode": "Choose a provider through OpenCode.",
    }
    choices = {}
    for name, specification in AGENTS.items():
        present = name in installed
        value = tk.BooleanVar(dialog, value=present)
        choices[name] = value
        label = specification["label"] + (" (installed)" if present else "")
        ttk.Checkbutton(
            content, text=label, variable=value, state="disabled" if present else "normal",
        ).pack(anchor="w", pady=(8, 2))
        ttk.Label(content, text=descriptions[name], wraplength=530).pack(anchor="w", padx=(24, 0))
    ttk.Label(
        content, text="The Jupyter AI interface is installed automatically if needed.\n"
        "Existing components and data are kept. Save notebooks before changes.",
        wraplength=560,
    ).pack(anchor="w", pady=(20, 10))
    hint = tk.StringVar(dialog)
    ttk.Label(content, textvariable=hint).pack(anchor="w", pady=(0, 12))
    actions = ttk.Frame(content)
    actions.pack(fill="x")

    def selection():
        return [name for name, value in choices.items() if name not in installed and value.get()]

    def refresh(*args):
        count = len(selection())
        install_button.configure(state="normal" if count else "disabled")
        hint.set(f"{count} connector(s) selected." if count else (
            "All connectors are already installed." if set(AGENTS) <= installed else "Select a connector to continue."
        ))

    def accept():
        names = selection()
        if names:
            dialog.destroy()
            on_install(names)

    install_button = ttk.Button(actions, text="Install selected", style="Action.TButton", command=accept)
    install_button.pack(side="right")
    ttk.Button(actions, text="Cancel", command=dialog.destroy).pack(side="right", padx=12)
    for value in choices.values():
        value.trace_add("write", refresh)
    refresh()
    dialog.bind("<Escape>", lambda event: dialog.destroy())
    dialog.wait_visibility()
    dialog.grab_set()
    dialog.focus_set()
    return dialog


def graphical(smoke_test=False, *, initial_root=None, on_ready=None, desktop=False):
    import tkinter as tk
    from tkinter import filedialog
    from tkinter import font
    from tkinter import messagebox
    from tkinter import scrolledtext
    from tkinter import ttk

    window = tk.Tk(className="SpectroChemPyAssistant")
    window_icon(window)
    window.title("SpectroChemPy Assistant")
    window.geometry(f"900x{max(600, min(760, window.winfo_screenheight() - 100))}")
    window.minsize(720, 600)
    fonts = configure_fonts(window, font)
    style = ttk.Style(window)
    style.theme_use("clam")
    style.configure(".", font=fonts["body"])
    style.configure("TFrame", background="#f6f7fa")
    style.configure("TLabel", background="#f6f7fa", font=fonts["body"])
    style.configure("Title.TLabel", font=fonts["title"], foreground="#15364e")
    style.configure("TCheckbutton", background="#f6f7fa", font=fonts["body"])
    style.configure("Action.TButton", font=fonts["action"], padding=(18, 9))
    style.configure("Secondary.TLabel", font=fonts["secondary"], foreground="#547087")
    style.configure("Status.TLabel", font=fonts["status"], foreground="#16334b")
    outer = ttk.Frame(window, padding=18, name="body")
    outer.pack(fill="both", expand=True)
    outer.columnconfigure(0, weight=1)
    outer.rowconfigure(0, weight=1)
    outer.rowconfigure(1, weight=0, minsize=180)
    viewport = tk.Canvas(outer, height=350, highlightthickness=0, background="#f6f7fa", name="form_viewport")
    viewport.grid(row=0, column=0, sticky="nsew", pady=(0, 10))
    scroll = ttk.Scrollbar(outer, orient="vertical", command=viewport.yview)
    scroll.grid(row=0, column=1, sticky="ns", pady=(0, 10))
    viewport.configure(yscrollcommand=scroll.set)
    frame = ttk.Frame(viewport)
    form = viewport.create_window(0, 0, window=frame, anchor="nw")

    def resize_form(event=None):
        viewport.itemconfigure(form, width=viewport.winfo_width())
        viewport.configure(scrollregion=viewport.bbox("all"))
        if frame.winfo_reqheight() > viewport.winfo_height():
            scroll.grid()
        else:
            viewport.yview_moveto(0)
            scroll.grid_remove()

    frame.bind("<Configure>", resize_form)
    viewport.bind("<Configure>", resize_form)
    header = hero(frame, fonts)
    header.pack(fill="x", pady=(0, 8))
    mode = tk.StringVar(value="manage" if initial_root is not None or (not smoke_test and uninstall_candidate(None, default_root())) else "create")
    modes = ttk.Frame(frame, name="workspace_modes")
    modes.pack(fill="x", pady=(0, 10))
    create_mode = ttk.Radiobutton(modes, text="Create a workspace", variable=mode, value="create")
    create_mode.pack(side="left", padx=(0, 24))
    manage_mode = ttk.Radiobutton(modes, text="Manage an existing workspace", variable=mode, value="manage")
    manage_mode.pack(side="left")
    folder_label = ttk.Label(frame, text="Workspace folder")
    folder_label.pack(anchor="w")
    destination = tk.StringVar(value=str(initial_root if initial_root is not None else Path.cwd() / ".installer-smoke-empty" if smoke_test else default_root()))
    location = ttk.Frame(frame)
    location.pack(fill="x", pady=(4, 10))
    entry = ttk.Entry(location, textvariable=destination)
    entry.pack(side="left", fill="x", expand=True)

    def browse():
        parent = filedialog.askdirectory(title="Choose the parent folder" if mode.get() == "create" else "Choose an installed workspace", mustexist=True, parent=window)
        if parent:
            destination.set(str(Path(parent) / "SpectroChemPy-Workspace" if mode.get() == "create" else Path(parent)))

    browse_button = ttk.Button(location, text="Browse...", command=browse)
    browse_button.pack(side="left", padx=(10, 0))
    version_row = ttk.Frame(frame)
    version_row.pack(fill="x", pady=(0, 4))
    ttk.Label(version_row, text="SpectroChemPy version").pack(side="left", padx=(0, 12))
    channel = tk.StringVar(value="Published release")
    channel_picker = ttk.Combobox(version_row, textvariable=channel, values=("Published release", "Release candidate", "Latest (master)", "Development (GitHub)", "Development sources"), state="readonly", width=22)
    channel_picker.pack(side="left")
    release = tk.StringVar(value=json.loads((Path(__file__).parent / "assets" / "profile.json").read_text())["base"][0].split("==")[1])
    source_path = tk.StringVar()
    github_ref = tk.StringVar(value="master")
    version_hint = tk.StringVar(value="Enter an exact published version, for example 1.5.0.")
    choice = ttk.Entry(version_row, textvariable=release)
    choice.pack(side="left", fill="x", expand=True, padx=10)

    def browse_source():
        folder = filedialog.askdirectory(title="Choose the SpectroChemPy development checkout", parent=window)
        if folder:
            source_path.set(folder)

    source_button = ttk.Button(version_row, text="Source folder...", command=browse_source, state="disabled")
    source_button.pack(side="left")

    def select_channel(event=None):
        development = channel.get() == "Development sources"
        choice.configure(state="disabled" if channel.get() in {"Latest (master)", "Release candidate"} else "normal")
        choice.configure(textvariable=source_path if development else (github_ref if channel.get() == "Development (GitHub)" else release))
        version_hint.set("Official GitHub: branch, tag or commit. Git is provided automatically if needed." if channel.get() == "Development (GitHub)" else ("Select a local SpectroChemPy source checkout." if development else "Enter an exact published version, for example 1.5.0."))
        if channel.get() == "Latest (master)":
            version_hint.set("Track the current official master commit. Latest updates are checked at configurator startup.")
        elif channel.get() == "Release candidate":
            version_hint.set("Install the latest published SpectroChemPy release candidate (RC).")
        source_button.configure(state="normal" if development else "disabled")

    channel_picker.bind("<<ComboboxSelected>>", select_channel)
    version_label = ttk.Label(frame, textvariable=version_hint, style="Secondary.TLabel", wraplength=680)
    version_label.pack(anchor="w", pady=(0, 6))
    included_label = ttk.Label(
        frame, text="Private Python and JupyterLab. Add optional AI agents and scientific plugins afterwards.",
        style="Secondary.TLabel", wraplength=680,
    )
    included_label.pack(anchor="w", pady=(0, 6))
    dashboard = tk.StringVar(value="Choose an installed workspace to see its software and JupyterLab status.")
    dashboard_label = ttk.Label(frame, textvariable=dashboard, style="Status.TLabel", wraplength=680, name="workspace_summary")
    shortcut = tk.BooleanVar(value=True)
    shortcut_checkbox = ttk.Checkbutton(
        frame, text="Create an application menu shortcut (Linux)", variable=shortcut
    )
    if sys.platform.startswith("linux"):
        shortcut_checkbox.pack(anchor="w", pady=(2, 0))
    auto_restart = tk.BooleanVar(value=True)
    restart_checkbox = ttk.Checkbutton(frame, text="Restart JupyterLab after extension changes", variable=auto_restart)
    restart_checkbox.pack(anchor="w", pady=(2, 0))
    panel = ttk.Frame(outer, name="progress_panel")
    panel.grid(row=1, column=0, columnspan=2, sticky="nsew")
    panel.columnconfigure(0, weight=1)
    panel.rowconfigure(2, weight=1)
    status = tk.StringVar(value="Ready. Internet required for downloads; no administrator access needed.")
    ttk.Label(panel, textvariable=status, style="Status.TLabel", wraplength=680, name="progress_status").grid(row=0, column=0, sticky="w", pady=(0, 6))
    progress = ttk.Progressbar(panel, mode="indeterminate")
    progress.grid(row=1, column=0, sticky="ew", pady=(0, 8))
    output = scrolledtext.ScrolledText(panel, height=8, font=fonts["log"], state="disabled", name="progress_log")
    output.grid(row=2, column=0, sticky="nsew")
    actions = ttk.Frame(outer, name="actions")
    actions.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(12, 0))
    events = queue.Queue()
    state = {"running": False, "installed": None}

    def append(text):
        output.configure(state="normal")
        output.insert("end", text + "\n")
        output.see("end")
        output.configure(state="disabled")

    def set_running(value):
        state["running"] = value
        for widget in (entry, browse_button, shortcut_checkbox, install_button, remove_button, connectors_button, plugins_button, preferences_button, manage_button, launch_button, channel_picker, choice, source_button, restart_checkbox, create_mode, manage_mode, connection_button, recovery_button, new_study_button, open_study_button, jupyter_connection_button):
            widget.configure(state="disabled" if value else "normal")
        if value:
            progress.start(15)
        else:
            progress.stop()
            channel_picker.configure(state="readonly")
            select_channel()
            recognize_workspace()

    def install():
        if mode.get() != "create":
            return
        try:
            if channel.get() == "Published release" and not release.get().strip():
                raise ValueError("Enter an exact published version")
            if channel.get() == "Development (GitHub)" and not github_ref.get().strip():
                raise ValueError("Enter a GitHub branch, tag or commit first")
            if channel.get() == "Development sources" and not source_path.get().strip():
                raise ValueError("Choose the SpectroChemPy source folder first")
            installer = Installer(
                destination.get(), ai=False, shortcut=shortcut.get(),
                emit=lambda line: events.put(("log", line)),
                scp_channel="latest" if channel.get() == "Latest (master)" else "rc" if channel.get() == "Release candidate" else None,
                scp_version=release.get().strip() if channel.get() == "Published release" else None,
                scp_source=source_path.get().strip() if channel.get() == "Development sources" else None,
                scp_github="master" if channel.get() == "Latest (master)" else github_ref.get().strip() if channel.get() == "Development (GitHub)" else None,
            )
        except Exception as exc:
            messagebox.showerror("Installation", str(exc), parent=window)
            return
        set_running(True)
        status.set("Installing... The first download may take a few minutes.")

        def worker():
            try:
                events.put(("ready", installer.run()))
            except Exception as exc:
                events.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def open_workspace():
        folder = uninstall_candidate(None, destination.get())
        if folder is None:
            messagebox.showerror("Choose a workspace", "Choose an installed workspace first.", parent=window)
            return
        set_running(True)
        status.set("Starting JupyterLab... The first launch can take a minute.")
        state["startup_dialog"] = startup_dialog(window)
        append("Starting JupyterLab. Waiting for the local server to be ready...")

        def worker():
            try:
                started = time.time()
                process = launch(folder)
                url = wait_for_jupyter(folder, process, started)
                events.put(("launched", url))
            except Exception as exc:
                events.put(("launch-error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def start_study():
        folder = uninstall_candidate(None, destination.get())
        if folder:
            study_dialog(window, folder, lambda values, opened: build_study(folder, values, opened))

    def build_study(folder, values, opened):
        set_running(True)
        status.set("Creating the study folder and data reference...")

        def worker():
            try:
                created = create_study(folder, **values)
                events.put(("study-created", (folder, created, opened)))
            except Exception as exc:
                events.put(("error", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def choose_study():
        folder = uninstall_candidate(None, destination.get())
        if folder:
            try:
                study_picker(window, folder, lambda selected: launch_study(folder, selected), start_study)
            except (OSError, ValueError) as exc:
                messagebox.showerror("Open study", str(exc), parent=window)

    def launch_study(folder, selected):
        set_running(True)
        status.set("Opening the study in JupyterLab...")
        state["startup_dialog"] = startup_dialog(window)

        def worker():
            try:
                url = open_study(folder, selected, emit=lambda text: events.put(("log", text)))
                events.put(("launched", url))
            except Exception as exc:
                events.put(("launch-error", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def connect_ai():
        folder = uninstall_candidate(None, destination.get())
        if folder:
            connection_dialog(window, folder)

    def show_jupyter_connection():
        folder = uninstall_candidate(None, destination.get())
        if not folder:
            return
        set_running(True)
        status.set("Reading the local JupyterLab connection...")
        def worker():
            try:
                events.put(("jupyter-connection", (folder, running_servers(folder))))
            except Exception as exc:
                events.put(("error", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def recover():
        folder = uninstall_candidate(None, destination.get())
        if folder:
            recovery_dialog(window, folder, lambda identifier: begin_change(
                folder, lambda: restore_snapshot(folder, identifier, emit=lambda line: events.put(("log", line))), "plugins-ready"))

    def add_connectors():
        folder = uninstall_candidate(None, destination.get())
        if folder is None:
            folder = filedialog.askdirectory(
                title="Choose the existing SpectroChemPy workspace",
                initialdir=str(default_root() if default_root().is_dir() else Path.home()),
                parent=window,
            )
        if not folder:
            return
        try:
            folder, manifest = read_installation(folder)
            if manifest.get("status") != "ready":
                raise ValueError("Install the workspace first, then choose its AI connectors.")
        except ValueError as exc:
            messagebox.showerror("Choose an installed workspace", str(exc), parent=window)
            return
        connector_dialog(window, folder, manifest, lambda names: install_agents(folder, names))

    def install_agents(folder, names):
        begin_change(folder, lambda: configure_existing(folder, names, emit=lambda line: events.put(("log", line))), "connectors-ready")

    def scientific_software(selections=None, automatic=None):
        folder = uninstall_candidate(None, destination.get())
        if not folder:
            return
        set_running(True)
        status.set("Checking scientific versions…")
        def worker():
            try:
                root, manifest = read_installation(folder)
                inventory = inspect_extensions(root)
                checked = check_updates(root, selections, inventory=inventory, emit=lambda text: events.put(("log", text)))
                if automatic is not None:
                    manifest = {**manifest, "auto_update_latest": automatic}
                events.put(("scientific", (root, manifest, inventory, checked)))
            except Exception as exc:
                events.put(("error", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def apply_scientific(root, selections, automatic):
        if selections:
            begin_change(root, lambda: update_scientific(root, selections, auto_update_latest=automatic,
                         emit=lambda text: events.put(("log", text))), "plugins-ready")
        else:
            try:
                save_automatic_updates(root, automatic)
                status.set("Automatic Latest update preference saved. No software or open kernel changed.")
            except Exception as exc:
                messagebox.showerror("Scientific software", str(exc), parent=window)

    def show_preferences():
        folder = uninstall_candidate(None, destination.get())
        if not folder:
            return
        set_running(True)
        status.set("Reading SpectroChemPy preferences…")

        def worker():
            try:
                events.put(("preferences", (folder, read_preferences(folder))))
            except Exception as exc:
                events.put(("error", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def store_preferences(folder, values, revision, completed):
        set_running(True)
        status.set("Validating SpectroChemPy preferences…")

        def worker():
            try:
                save_preferences(folder, values, revision)
            except Exception as exc:
                events.put(("preferences-saved", (completed, str(exc))))
            else:
                events.put(("preferences-saved", (completed, None)))
        threading.Thread(target=worker, daemon=True).start()

    def add_plugins():
        folder = uninstall_candidate(None, destination.get())
        if folder is None:
            folder = filedialog.askdirectory(title="Choose the existing SpectroChemPy workspace", parent=window)
        if not folder:
            return
        try:
            folder, manifest = read_installation(folder)
            if manifest.get("status") != "ready":
                raise ValueError("Install the workspace before adding scientific plugins.")
        except ValueError as exc:
            messagebox.showerror("Choose an installed workspace", str(exc), parent=window)
            return
        plugin_dialog(window, folder, manifest, lambda official, external: install_scientific_plugins(folder, official, external))

    def install_scientific_plugins(folder, official, external):
        begin_change(folder, lambda: install_plugins(folder, official, external, emit=lambda line: events.put(("log", line))), "plugins-ready")

    def manage_installed():
        state["restarted"] = False
        folder = uninstall_candidate(None, destination.get())
        if folder is None:
            folder = filedialog.askdirectory(title="Choose an installed workspace", parent=window)
        if not folder:
            return
        set_running(True)
        status.set("Reading installed plugins and connectors...")

        def worker():
            try:
                root, _ = read_installation(folder)
                events.put(("inventory", (root, inspect_extensions(root))))
            except Exception as exc:
                events.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def change_extension(root, kind, component, action, source):
        if action == "refresh":
            manage_installed()
        else:
            begin_change(root, lambda: manage_extension(root, kind, component, action, source=source, emit=lambda line: events.put(("log", line))), "inventory")

    def begin_change(root, operation, success):
        set_running(True)
        state["restarted"] = False
        restart_enabled = auto_restart.get()
        status.set("Checking JupyterLab before changing extensions...")

        def inspect():
            try:
                servers = running_servers(root)
                if servers:
                    if not restart_enabled:
                        raise ValueError("Close JupyterLab first, or enable automatic restart before changing extensions.")
                    events.put(("restart-confirm", (root, operation, success, servers)))
                else:
                    execute_change(root, operation, success, [])
            except Exception as exc:
                events.put(("error", str(exc)))

        threading.Thread(target=inspect, daemon=True).start()

    def execute_change(root, operation, success, servers, *, save_mode=None):
        def phase(text):
            events.put(("phase", text))
            events.put(("log", text))

        def worker():
            try:
                result = apply_change(root, operation, servers, emit=phase, save_mode=save_mode, **({"desktop": True} if desktop else {}))
                events.put(("change-finished", (root, success, result, bool(servers))))
            except Exception as exc:
                events.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def dismiss_startup():
        popup = state.pop("startup_dialog", None)
        if popup and popup.winfo_exists():
            popup.destroy()

    def remove():
        folder = uninstall_candidate(None, destination.get())
        if folder is None:
            folder = filedialog.askdirectory(
                title="Select the installed SpectroChemPy-Workspace folder",
                initialdir=str(default_root() if default_root().is_dir() else Path.home()),
                mustexist=True,
                parent=window,
            )
        if not folder:
            return
        try:
            folder, manifest = read_installation(folder)
        except ValueError as exc:
            messagebox.showerror("Choose the installation folder", str(exc), parent=window)
            return
        if manifest.get("status") == "uninstalled":
            messagebox.showinfo("Software already removed", f"Your workspace is preserved in:\n{folder / 'workspace'}", parent=window)
            return
        if not messagebox.askyesno(
            "Remove software", f"Remove Python, SpectroChemPy and JupyterLab from:\n{folder}\n\n"
            "Your notebooks and data in workspace/ will be kept.\n"
            "Close JupyterLab and its kernels first.", parent=window,
        ):
            return
        try:
            saved = uninstall(folder)
        except Exception as exc:
            messagebox.showerror("Uninstall", str(exc), parent=window)
        else:
            state["installed"] = None
            launch_button.configure(state="disabled")
            install_button.configure(state="normal")
            status.set(f"Software removed. Your workspace was kept in {saved}")
            messagebox.showinfo("Software removed", f"Data kept in:\n{saved}", parent=window)

    maintenance = ttk.Frame(actions)
    maintenance.pack(fill="x", pady=(0, 10))
    primary = ttk.Frame(actions)
    primary.pack(fill="x")
    install_button = ttk.Button(primary, text="Install", style="Action.TButton", command=install)
    install_button.pack(side="right")
    manage_button = ttk.Button(primary, text="Manage installed...", command=manage_installed)
    manage_button.pack(side="left")
    launch_button = ttk.Button(primary, text="Open SpectroChemPy Assistant", command=open_workspace, state="disabled")
    launch_button.pack(side="right", padx=10)
    remove_button = ttk.Button(maintenance, text="Uninstall...", command=remove)
    remove_button.pack(side="left")
    connectors_button = ttk.Button(maintenance, text="Install AI connectors...", command=add_connectors)
    connectors_button.pack(side="left", padx=10)
    plugins_button = ttk.Button(maintenance, text="Scientific software…", command=scientific_software)
    plugins_button.pack(side="left")

    guidance = ttk.Frame(actions)
    guidance.pack(fill="x", pady=(0, 8), before=maintenance)
    connection_button = ttk.Button(guidance, text="Connect your AI...", command=connect_ai)
    connection_button.pack(side="left")
    recovery_button = ttk.Button(guidance, text="Restore previous software...", command=recover)
    recovery_button.pack(side="left", padx=10)
    preferences_button = ttk.Button(guidance, text="SpectroChemPy preferences…", command=show_preferences)
    preferences_button.pack(side="left")

    study_actions = ttk.Frame(actions)
    new_study_button = ttk.Button(study_actions, text="New study...", command=start_study)
    new_study_button.pack(side="left")
    open_study_button = ttk.Button(study_actions, text="Open study...", command=choose_study)
    open_study_button.pack(side="left", padx=10)
    jupyter_connection_button = ttk.Button(study_actions, text="JupyterLab connection...", command=show_jupyter_connection)
    jupyter_connection_button.pack(side="left")

    def show_mode(*args):
        creation = mode.get() == "create"
        folder_label.configure(text="New workspace folder (new or empty)" if creation else "Installed workspace folder")
        for widget in (version_row, version_label, included_label, shortcut_checkbox):
            widget.pack_forget()
        dashboard_label.pack_forget()
        restart_checkbox.pack_forget()
        if creation:
            version_row.pack(fill="x", pady=(0, 4))
            version_label.pack(anchor="w", pady=(0, 6))
            included_label.pack(anchor="w", pady=(0, 6))
            if sys.platform.startswith("linux"):
                shortcut_checkbox.pack(anchor="w", pady=(2, 0))
            maintenance.pack_forget()
            guidance.pack_forget()
            study_actions.pack_forget()
            manage_button.pack_forget()
            launch_button.pack_forget()
            install_button.pack(side="right")
        else:
            dashboard_label.pack(anchor="w", pady=(4, 10))
            restart_checkbox.pack(anchor="w", pady=(2, 0))
            study_actions.pack(fill="x", pady=(0, 8), before=primary)
            guidance.pack(fill="x", pady=(0, 8), before=primary)
            maintenance.pack(fill="x", pady=(0, 10), before=primary)
            install_button.pack_forget()
            manage_button.pack(side="left")
            launch_button.pack(side="right", padx=10)
        recognize_workspace()

    def recognize_workspace(*args):
        if state["running"]:
            return
        root = uninstall_candidate(None, destination.get())
        ready = root is not None and read_installation(root)[1].get("status") == "ready"
        launch_button.configure(state="normal" if ready else "disabled")
        install_button.configure(state="disabled" if ready else "normal")
        for button in (remove_button, connectors_button, plugins_button, preferences_button, manage_button, connection_button, recovery_button, new_study_button, open_study_button, jupyter_connection_button):
            button.configure(state="normal" if ready and mode.get() == "manage" else "disabled")
        if not ready:
            dashboard.set("Choose a ready installed workspace to manage its software.")
        elif mode.get() == "manage" and state.get("dashboard_root") != str(root):
            state["dashboard_root"] = str(root)
            dashboard.set("Reading installed versions and JupyterLab status...")
            state["dashboard_pending"] = str(root)
            for widget in (launch_button, new_study_button, open_study_button):
                widget.configure(state="disabled")

            def inspect_dashboard():
                try:
                    inventory = inspect_extensions(root, emit=lambda text: None)
                    server = "running" if running_servers(root) else "closed"
                    text = workspace_summary(inventory, server)
                    events.put(("dashboard", (str(root), text)))
                    checked = check_updates(root, inventory=inventory, emit=lambda line: events.put(("log", line)))
                    text = workspace_summary(inventory, server, checked)
                    attempted = state.setdefault("automatic_checked", set())
                    if str(root) not in attempted:
                        attempted.add(str(root))
                        selected_latest = startup_selection(checked)
                        if selected_latest:
                            events.put(("automatic-latest", (root, selected_latest)))
                except Exception:
                    text = "Workspace found. Unable to read its software; see Manage installed... or restore previous software."
                events.put(("dashboard-ready", (str(root), text)))
            threading.Thread(target=inspect_dashboard, daemon=True).start()

    mode.trace_add("write", show_mode)
    destination.trace_add("write", recognize_workspace)
    show_mode()

    def drain():
        try:
            while True:
                kind, payload = events.get_nowait()
                if kind == "automatic-latest":
                    root, selections = payload
                    if str(root) == destination.get():
                        state["pending_latest"] = (root, selections)
                elif kind == "preferences":
                    set_running(False)
                    root, values = payload
                    status.set("Edit workspace preferences, then Save or Cancel.")
                    state["preferences_dialog"] = preferences_dialog(window, root, values,
                        lambda selected, revision, completed, root=root: store_preferences(root, selected, revision, completed))
                elif kind == "preferences-saved":
                    completed, problem = payload
                    set_running(False)
                    completed(problem)
                    status.set("Preferences not saved. Correct the values or Cancel." if problem else
                               "Preferences saved for new kernels. Existing studies and open kernels were kept.")
                elif kind == "scientific":
                    set_running(False)
                    root, manifest, inventory, checked = payload
                    state["scientific_dialog"] = scientific_software_dialog(window, root, manifest, inventory, checked,
                        lambda selections, automatic, managed_root=root: apply_scientific(managed_root, selections, automatic),
                        scientific_software, add_plugins)
                elif kind in {"dashboard", "dashboard-ready"}:
                    root_name, text = payload
                    if root_name == destination.get():
                        dashboard.set(text)
                        if kind == "dashboard-ready":
                            state["dashboard_pending"] = None
                            if not state["running"]:
                                for widget in (launch_button, new_study_button, open_study_button):
                                    widget.configure(state="normal")
                elif kind == "jupyter-connection":
                    folder, servers = payload
                    set_running(False)
                    if servers:
                        status.set("JupyterLab connection ready. Copy its link to another browser.")
                        jupyter_connection_dialog(window, folder, servers)
                    else:
                        status.set("JupyterLab is not running. Open it first to view its connection.")
                elif kind == "study-created":
                    root, created, opened = payload
                    set_running(False)
                    append(f"Study created: {created}. No scientific processing has been applied.")
                    status.set(f"Study ready: {created.name}")
                    if opened:
                        launch_study(root, created)
                elif kind == "log":
                    append(payload)
                elif kind == "restart-confirm":
                    root, operation, success, servers = payload
                    def decided(choice, root=root, operation=operation, success=success, servers=servers):
                        if choice in {"save", "manual"}:
                            execute_change(root, operation, success, servers, save_mode=choice)
                        else:
                            set_running(False)
                            status.set("Changes cancelled. JupyterLab was left running.")

                    restart_choice_dialog(window, decided)
                elif kind == "phase":
                    status.set(payload)
                    if payload.startswith("Starting JupyterLab") and "startup_dialog" not in state:
                        state["startup_dialog"] = startup_dialog(window)
                elif kind == "change-finished":
                    root, success, result, restarted = payload
                    state["restarted"] = restarted
                    dismiss_startup()
                    events.put((success, (root, result) if success == "inventory" else root))
                elif kind in ("ready", "connectors-ready", "plugins-ready"):
                    set_running(False)
                    state["installed"] = payload
                    state["dashboard_root"] = None
                    mode.set("manage")
                    destination.set(str(payload))
                    install_button.configure(state="disabled")
                    launch_button.configure(state="normal")
                    if kind == "connectors-ready":
                        connection_dialog(window, payload)
                    status.set("Changes applied. JupyterLab restarted." if state.get("restarted") and kind != "ready" else "Workspace ready. Open SpectroChemPy Assistant to use your installed components.")
                elif kind == "inventory":
                    set_running(False)
                    root, data = payload
                    state["installed"] = root
                    destination.set(str(root))
                    install_button.configure(state="disabled")
                    state["dashboard_root"] = None
                    recognize_workspace()
                    status.set("Changes applied. JupyterLab restarted." if state.get("restarted") else "Installed extensions. Select a component to manage.")
                    management_dialog(window, root, data, lambda category, component, action, source, managed_root=root: change_extension(managed_root, category, component, action, source))
                elif kind in ("launched", "launch-error"):
                    set_running(False)
                    dismiss_startup()
                    if kind == "launched":
                        status.set("JupyterLab is ready in your browser.")
                        append(f"JupyterLab is ready: {payload}")
                    else:
                        status.set("JupyterLab startup needs attention. See logs/jupyter.log.")
                        messagebox.showwarning("JupyterLab startup", payload, parent=window)
                elif kind == "error":
                    dismiss_startup()
                    set_running(False)
                    status.set("Operation stopped. The log is kept in the selected folder.")
                    append(payload)
                    messagebox.showerror("Operation stopped", payload, parent=window)
        except queue.Empty:
            pass
        popups = (state.get("scientific_dialog"), state.get("preferences_dialog"))
        if not state["running"] and state.get("pending_latest") and not any(popup and popup.winfo_exists() for popup in popups):
            root, selections = state.pop("pending_latest")
            try:
                _, current = read_installation(root)
            except ValueError:
                current = {}
            selections = {name: value for name, value in selections.items() if policies(current).get(name, {}).get("channel") == "latest"}
            if str(root) == destination.get() and current.get("auto_update_latest", True) and selections:
                begin_change(root, lambda root=root, selections=selections: update_scientific(root, selections,
                    emit=lambda line: events.put(("log", line))), "plugins-ready")
        window.after(100, drain)

    def close():
        if state["running"]:
            messagebox.showinfo("Installation in progress", "Please wait for installation to finish before closing this window.", parent=window)
        else:
            window.destroy()

    window.protocol("WM_DELETE_WINDOW", close)
    window.after(100, drain)
    if smoke_test:
        print(f"Interface font: {fonts['body'].actual('family')}; proportional: {not fonts['body'].metrics('fixed')}")

        def smoke_dialogs():
            dialog = connector_dialog(window, Path.cwd(), {}, lambda names: None)
            window.after(100, dialog.destroy)

            def scientific_dialog():
                dialog = plugin_dialog(window, Path.cwd(), {}, lambda official, external: None)
                window.after(100, dialog.destroy)
                def other_dialogs():
                    versions_dialog = scientific_software_dialog(window, Path.cwd(), {}, {"packages": [], "plugins": [], "connectors": []},
                        {"components": []}, lambda *args: None, lambda *args: None, lambda: None)
                    window.after(100, versions_dialog.destroy)
                    manager = management_dialog(window, Path.cwd(), {"plugins": [], "connectors": []}, lambda *args: None)
                    window.after(100, manager.destroy)

                    def launch_popup():
                        popup = startup_dialog(window)
                        window.after(100, popup.destroy)

                        def save_choice_popup():
                            choice = restart_choice_dialog(window, lambda value: window.after(100, window.destroy))
                            window.after(100, lambda: window.tk.eval(choice.protocol("WM_DELETE_WINDOW")))

                        window.after(200, save_choice_popup)

                    window.after(200, launch_popup)

                window.after(200, other_dialogs)

            window.after(200, scientific_dialog)

        window.after(100, smoke_dialogs)
    if on_ready is not None:
        window.after_idle(on_ready)
    window.mainloop()
    return 0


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
    parser.add_argument("--gui-smoke-test", action="store_true", help=argparse.SUPPRESS)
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
        return graphical(args.gui_smoke_test)
    except Exception as exc:
        print(f"SpectroChemPy Assistant failed: {exc}", file=sys.stderr)
        return 1
