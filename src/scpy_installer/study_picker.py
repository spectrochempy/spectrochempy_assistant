"""Choose recognized studies from the current workspace, not arbitrary folders."""

from scpy_installer.studies import list_studies
from scpy_installer.studies import read_study


def study_picker(parent, root, on_open, on_create):
    import tkinter as tk
    from tkinter import messagebox
    from tkinter import ttk

    catalogue = list_studies(root)
    choices = catalogue["studies"]
    dialog = tk.Toplevel(parent)
    dialog.title("Open study")
    dialog.geometry("760x480")
    dialog.minsize(540, 360)
    dialog.transient(parent)
    frame = ttk.Frame(dialog, padding=20)
    frame.pack(fill="both", expand=True)
    frame.columnconfigure(0, weight=1)
    frame.rowconfigure(3, weight=1)
    ttk.Label(frame, text="Open a study", style="Title.TLabel").grid(row=0, column=0, sticky="w")
    workspace = ttk.Label(frame, text=f"Studies in this workspace:\n{root / 'workspace/studies'}", style="Secondary.TLabel")
    workspace.grid(row=1, column=0, sticky="ew", pady=(8, 10))
    workspace.bind("<Configure>", lambda event: workspace.configure(wraplength=max(200, event.width)))
    text = "Select a study to open its notebook in JupyterLab."
    if not choices:
        text = "No recognized studies in this workspace yet. Choose New study to create one."
    help_text = ttk.Label(frame, text=text)
    help_text.grid(row=2, column=0, sticky="ew", pady=(0, 10))
    help_text.bind("<Configure>", lambda event: help_text.configure(wraplength=max(200, event.width)))
    table = ttk.Frame(frame)
    table.grid(row=3, column=0, sticky="nsew")
    table.columnconfigure(0, weight=1)
    table.rowconfigure(0, weight=1)
    tree = ttk.Treeview(table, columns=("title", "folder"), show="headings", selectmode="browse", name="study_choices")
    tree.heading("title", text="Study")
    tree.heading("folder", text="Folder")
    tree.column("title", width=400, minwidth=140)
    tree.column("folder", width=220, minwidth=100)
    tree.grid(row=0, column=0, sticky="nsew")
    scroll = ttk.Scrollbar(table, orient="vertical", command=tree.yview)
    scroll.grid(row=0, column=1, sticky="ns")
    tree.configure(yscrollcommand=scroll.set)
    for index, choice in enumerate(choices):
        tree.insert("", "end", iid=str(index), values=(choice["title"], choice["folder"].name))
    if catalogue["skipped"]:
        ttk.Label(frame, text=f"{catalogue['skipped']} unrecognized folder(s) omitted. No files were changed.",
                  style="Secondary.TLabel").grid(row=4, column=0, sticky="w", pady=(8, 0))
    actions = ttk.Frame(frame)
    actions.grid(row=5, column=0, sticky="ew", pady=(16, 0))

    def accept(event=None):
        selected = tree.selection()
        if not selected:
            return "break"
        try:
            folder = read_study(root, choices[int(selected[0])]["folder"])
        except (OSError, ValueError) as exc:
            messagebox.showerror("Open study", f"This study is no longer available. Reopen the list to refresh it.\n\n{exc}", parent=dialog)
            return "break"
        dialog.destroy()
        on_open(folder)
        return "break"

    def create():
        dialog.destroy()
        on_create()

    open_button = ttk.Button(actions, text="Open study", style="Action.TButton", command=accept, state="disabled")
    open_button.pack(side="right")
    cancel_button = ttk.Button(actions, text="Cancel", command=dialog.destroy)
    cancel_button.pack(side="right", padx=10)
    create_button = ttk.Button(actions, text="New study...", command=create)
    create_button.pack(side="left")

    def activate_button(event):
        event.widget.invoke()
        return "break"

    for button in (open_button, cancel_button, create_button):
        button.bind("<Return>", activate_button)
    tree.bind("<<TreeviewSelect>>", lambda event: open_button.configure(state="normal" if tree.selection() else "disabled"))
    tree.bind("<Double-1>", lambda event: accept() if tree.identify_row(event.y) else None)
    tree.bind("<Return>", accept)
    dialog.bind("<Escape>", lambda event: dialog.destroy())
    dialog.wait_visibility()
    dialog.grab_set()
    tree.focus_set()
    return dialog
