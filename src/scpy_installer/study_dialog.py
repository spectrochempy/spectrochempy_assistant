"""Create a study with a small notebook and explicit external-data choices."""

from pathlib import Path

from scpy_installer.studies import study_slug


def study_dialog(window, root, on_create):
    import tkinter as tk
    from tkinter import filedialog
    from tkinter import messagebox
    from tkinter import ttk

    dialog = tk.Toplevel(window)
    dialog.title("New study")
    dialog.transient(window)
    dialog.geometry("790x590")
    dialog.minsize(720, 550)
    frame = ttk.Frame(dialog, padding=24)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="New study", style="Title.TLabel").pack(anchor="w")
    ttk.Label(frame, text="One study folder: notebook, context and history, software versions and results.", wraplength=720).pack(anchor="w", pady=(6, 12))
    title = tk.StringVar()
    ttk.Label(frame, text="Study title").pack(anchor="w")
    name = ttk.Entry(frame, textvariable=title, name="study_title")
    name.pack(fill="x", pady=(4, 6))
    preview = tk.StringVar(value=str(root / "workspace/studies"))
    ttk.Label(frame, textvariable=preview, style="Secondary.TLabel", wraplength=720).pack(anchor="w", pady=(0, 10))
    language = tk.StringVar(value="English")
    row = ttk.Frame(frame)
    row.pack(fill="x", pady=(0, 12))
    ttk.Label(row, text="Notebook and study notes language").pack(side="left", padx=(0, 12))
    ttk.Combobox(row, textvariable=language, values=("English", "Français"), state="readonly", width=16, name="study_language").pack(side="left")
    external = tk.BooleanVar(value=False)
    ttk.Radiobutton(frame, text="Create an empty local data folder", variable=external, value=False).pack(anchor="w")
    ttk.Radiobutton(frame, text="Use an existing data folder (no copy)", variable=external, value=True).pack(anchor="w", pady=(4, 6))
    data = tk.StringVar()
    location = ttk.Frame(frame)
    location.pack(fill="x")
    path = ttk.Entry(location, textvariable=data, name="study_data")
    path.pack(side="left", fill="x", expand=True)

    def browse():
        folder = filedialog.askdirectory(title="Choose the existing data folder", mustexist=True, parent=dialog)
        if folder:
            data.set(folder)
            external.set(True)

    browse_button = ttk.Button(location, text="Browse...", command=browse)
    browse_button.pack(side="left", padx=(10, 0))
    linked = tk.BooleanVar(value=True)
    link_checkbox = ttk.Checkbutton(frame, text="Show linked data in the JupyterLab file browser", variable=linked)
    link_checkbox.pack(anchor="w", pady=(8, 4))
    ttk.Label(frame, text="Linked files remain at their original location. File permissions still apply:\n"
              "the link does not make originals read-only. For unsupported links or Windows\n"
              "network folders, uncheck the option; notebooks can still read the external path.",
              style="Secondary.TLabel", wraplength=720).pack(anchor="w", pady=(0, 10))
    opened = tk.BooleanVar(value=True)
    ttk.Checkbutton(frame, text="Open the study in JupyterLab after creation", variable=opened).pack(anchor="w")
    actions = ttk.Frame(frame)
    actions.pack(fill="x", side="bottom", pady=(16, 0))

    def refresh(*args):
        try:
            preview.set(str(root / "workspace/studies" / study_slug(title.get())))
        except ValueError:
            preview.set(str(root / "workspace/studies"))
        path.configure(state="normal" if external.get() else "disabled")
        browse_button.configure(state="normal" if external.get() else "disabled")
        link_checkbox.configure(state="normal" if external.get() else "disabled")

    def accept():
        if not title.get().strip() or (external.get() and not data.get().strip()):
            messagebox.showerror("New study", "Enter a study title and choose the existing data folder if selected.", parent=dialog)
            return
        values = {"title": title.get(), "language": "fr" if language.get() == "Français" else "en",
                  "data_dir": Path(data.get()).expanduser() if external.get() else None, "link_data": linked.get()}
        should_open = opened.get()
        dialog.destroy()
        on_create(values, should_open)

    ttk.Button(actions, text="Create study", style="Action.TButton", command=accept).pack(side="right")
    ttk.Button(actions, text="Cancel", command=dialog.destroy).pack(side="right", padx=10)
    title.trace_add("write", refresh)
    external.trace_add("write", refresh)
    refresh()
    dialog.wait_visibility()
    dialog.grab_set()
    name.focus_set()
    return dialog
