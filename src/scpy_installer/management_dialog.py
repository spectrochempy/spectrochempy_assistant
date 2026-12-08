"""Installed extension list and explicit individual maintenance actions."""

from pathlib import Path


def management_dialog(window, root, inventory, on_action):
    import tkinter as tk
    from tkinter import filedialog
    from tkinter import messagebox
    from tkinter import ttk

    dialog = tk.Toplevel(window)
    dialog.title("Manage installed extensions")
    dialog.transient(window)
    dialog.geometry("900x520")
    dialog.minsize(700, 420)
    frame = ttk.Frame(dialog, padding=24)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Installed extensions", style="Title.TLabel").pack(anchor="w")
    ttk.Label(frame, text=str(root), wraplength=800).pack(anchor="w", pady=(6, 14))
    tabs = ttk.Notebook(frame)
    tabs.pack(fill="both", expand=True)
    trees = {}
    entries = {}
    for kind, title in (("plugins", "Scientific plugins"), ("connectors", "AI connectors")):
        page = ttk.Frame(tabs, padding=10)
        tabs.add(page, text=title)
        tree = ttk.Treeview(page, columns=("name", "version", "source"), show="headings", selectmode="browse")
        for column, width in (("name", 190), ("version", 340), ("source", 130)):
            tree.heading(column, text=column.title())
            tree.column(column, width=width, minwidth=80)
        scroll = ttk.Scrollbar(page, orient="vertical", command=tree.yview)
        horizontal = ttk.Scrollbar(page, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=scroll.set, xscrollcommand=horizontal.set)
        horizontal.pack(side="bottom", fill="x")
        scroll.pack(side="right", fill="y")
        tree.pack(fill="both", expand=True)
        trees[kind] = tree
        entries[kind] = {}
        for index, item in enumerate(inventory[kind]):
            key = str(index)
            entries[kind][key] = item
            tree.insert("", "end", iid=key, values=(item["name"], item["version"], item["source"]))
    detail = tk.StringVar(dialog, value="Select a component. Save notebooks before changes; automatic restart is available.")
    ttk.Label(frame, textvariable=detail, wraplength=810).pack(anchor="w", pady=(14, 6))
    ttk.Label(frame, text="Updates keep other scientific package versions. OpenCode stays on compatible 1.x.\n"
              "Before updates, a verified software restore point is saved locally (uses disk space).\n"
              "Uninstall keeps notebooks, data, accounts and shared dependencies.", wraplength=810).pack(anchor="w", pady=(0, 14))
    actions = ttk.Frame(frame)
    actions.pack(fill="x")

    def selected():
        kind = "plugins" if tabs.index(tabs.select()) == 0 else "connectors"
        selection = trees[kind].selection()
        return kind, entries[kind].get(selection[0]) if selection else None

    def refresh(event=None):
        _, item = selected()
        for button in (update, remove):
            button.configure(state="normal" if item else "disabled")
        detail.set(f"{item['id']}  |  {item['version']}" if item else "No component selected in this tab.")

    def act(action):
        kind, item = selected()
        if not item:
            return
        source = None
        if action == "uninstall" and not messagebox.askyesno(
            "Uninstall extension", f"Uninstall {item['name']} from this workspace?\n\nNotebooks, data and account settings are kept.", parent=dialog,
        ):
            return
        if action == "update" and kind == "plugins":
            if item["source"] in {"wheel", "direct"}:
                source = filedialog.askopenfilename(parent=dialog, title="Choose the replacement plugin wheel", filetypes=[("Python wheel", "*.whl")])
                if not source:
                    return
            elif item["source"] == "project" and not Path(item["path"]).is_dir():
                source = filedialog.askdirectory(parent=dialog, title="Choose the plugin project folder")
                if not source:
                    return
        dialog.destroy()
        on_action(kind, item["id"], action, source)

    update = ttk.Button(actions, text="Update selected", command=lambda: act("update"), state="disabled")
    update.pack(side="left")
    remove = ttk.Button(actions, text="Uninstall selected...", command=lambda: act("uninstall"), state="disabled")
    remove.pack(side="left", padx=10)
    def reload_list():
        dialog.destroy()
        on_action("plugins", "", "refresh", None)

    ttk.Button(actions, text="Refresh", command=reload_list).pack(side="left", padx=10)
    ttk.Button(actions, text="Close", command=dialog.destroy).pack(side="right")
    for tree in trees.values():
        tree.bind("<<TreeviewSelect>>", refresh)
    tabs.bind("<<NotebookTabChanged>>", refresh)
    dialog.wait_visibility()
    dialog.grab_set()
    return dialog


def startup_dialog(window):
    import tkinter as tk
    from tkinter import ttk

    dialog = tk.Toplevel(window)
    dialog.title("Starting SpectroChemPy")
    dialog.transient(window)
    frame = ttk.Frame(dialog, padding=28)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Starting JupyterLab...", style="Title.TLabel").pack(anchor="w")
    ttk.Label(frame, text="The first launch can take a minute.\nYour browser will open automatically.").pack(anchor="w", pady=14)
    progress = ttk.Progressbar(frame, mode="indeterminate", length=420)
    progress.pack(fill="x")
    progress.start(15)
    dialog.protocol("WM_DELETE_WINDOW", dialog.withdraw)
    return dialog
