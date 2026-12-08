"""Optional scientific plugin selection, separate from account connectors."""

from scpy_installer.plugins import OFFICIAL
from scpy_installer.plugins import plugin_requests


def plugin_dialog(window, root, manifest, on_install):
    import tkinter as tk
    from tkinter import filedialog
    from tkinter import messagebox
    from tkinter import ttk

    dialog = tk.Toplevel(window)
    dialog.title("Install scientific plugins")
    dialog.transient(window)
    dialog.resizable(False, False)
    content = ttk.Frame(dialog, padding=24)
    content.pack(fill="both", expand=True)
    ttk.Label(content, text="Extend SpectroChemPy", style="Title.TLabel").pack(anchor="w")
    ttk.Label(content, text=f"Workspace: {root}", wraplength=600).pack(anchor="w", pady=(10, 14))
    ttk.Label(content, text="Official plugins", font="TkHeadingFont").pack(anchor="w")
    installed = {entry["package"]: entry["version"] for entry in manifest.get("scientific_plugins", [])}
    choices = {}
    for name, info in OFFICIAL.items():
        value = tk.BooleanVar(dialog)
        choices[name] = value
        suffix = f" (installed: {installed[info['package']]})" if info["package"] in installed else ""
        ttk.Checkbutton(content, text=f"{info['title']} - {info['description']}{suffix}", variable=value).pack(anchor="w", pady=4)
    ttk.Separator(content).pack(fill="x", pady=14)
    ttk.Label(content, text="External plugin (optional)", font="TkHeadingFont").pack(anchor="w")
    ttk.Label(content, text="PyPI package name (optionally ==version), local wheel or project folder.", wraplength=600).pack(anchor="w", pady=6)
    source = tk.StringVar(dialog)
    ttk.Entry(content, textvariable=source, width=65).pack(fill="x", pady=(0, 8))
    browse = ttk.Frame(content)
    browse.pack(fill="x")

    def choose_wheel():
        path = filedialog.askopenfilename(parent=dialog, title="Choose a plugin wheel", filetypes=[("Python wheel", "*.whl")])
        if path:
            source.set(path)

    def choose_project():
        path = filedialog.askdirectory(parent=dialog, title="Choose a plugin project folder")
        if path:
            source.set(path)

    ttk.Button(browse, text="Choose wheel...", command=choose_wheel).pack(side="left")
    ttk.Button(browse, text="Choose folder...", command=choose_project).pack(side="left", padx=10)
    ttk.Label(content, text="A plugin runs Python code: choose an external source you trust.\n"
              "Installed package versions are kept. Incompatible additions are refused.\n"
              "Save notebooks first. Automatic restart is available in the main window.", wraplength=600).pack(anchor="w", pady=18)
    actions = ttk.Frame(content)
    actions.pack(fill="x")

    def selected():
        return [name for name, value in choices.items() if value.get()], [source.get().strip()] if source.get().strip() else []

    def refresh(*args):
        official, external = selected()
        install_button.configure(state="normal" if official or external else "disabled")

    def accept():
        official, external = selected()
        try:
            plugin_requests(official, external)
        except ValueError as exc:
            messagebox.showerror("Choose a plugin", str(exc), parent=dialog)
            return
        dialog.destroy()
        on_install(official, external)

    install_button = ttk.Button(actions, text="Install selected", style="Action.TButton", command=accept)
    install_button.pack(side="right")
    ttk.Button(actions, text="Cancel", command=dialog.destroy).pack(side="right", padx=12)
    for value in [*choices.values(), source]:
        value.trace_add("write", refresh)
    refresh()
    dialog.bind("<Escape>", lambda event: dialog.destroy())
    dialog.wait_visibility()
    dialog.grab_set()
    dialog.focus_set()
    return dialog
