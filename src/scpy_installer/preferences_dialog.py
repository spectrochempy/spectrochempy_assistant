"""Workspace-scoped preferences with explicit Save and Cancel."""

from scpy_installer.preferences import DELIMITERS


def preferences_dialog(window, root, values, on_save):
    import tkinter as tk
    from tkinter import filedialog, ttk

    dialog = tk.Toplevel(window)
    dialog.title("SpectroChemPy preferences")
    dialog.transient(window)
    dialog.geometry("740x470")
    dialog.minsize(620, 440)
    outer = ttk.Frame(dialog, padding=24)
    outer.pack(fill="both", expand=True)
    actions = ttk.Frame(outer)
    actions.pack(side="bottom", fill="x", pady=(12, 0))
    viewport = tk.Canvas(outer, highlightthickness=0, background="#f6f7fa")
    scroll = ttk.Scrollbar(outer, orient="vertical", command=viewport.yview)
    scroll.pack(side="right", fill="y")
    viewport.pack(side="left", fill="both", expand=True)
    viewport.configure(yscrollcommand=scroll.set)
    frame = ttk.Frame(viewport)
    form = viewport.create_window(0, 0, window=frame, anchor="nw")

    def resize(event=None):
        viewport.itemconfigure(form, width=viewport.winfo_width())
        viewport.configure(scrollregion=viewport.bbox("all"))
        for widget in frame.winfo_children():
            if widget.winfo_class() == "TLabel":
                widget.configure(wraplength=max(200, viewport.winfo_width() - 8))

    frame.bind("<Configure>", resize)
    viewport.bind("<Configure>", resize)
    ttk.Label(frame, text="SpectroChemPy preferences", style="Title.TLabel").pack(anchor="w")
    ttk.Label(frame, text=f"Workspace: {root}", wraplength=670).pack(anchor="w", pady=(8, 18))
    ttk.Label(frame, text="Default data folder").pack(anchor="w")
    row = ttk.Frame(frame)
    row.pack(fill="x", pady=(5, 14))
    directory = tk.StringVar(dialog, value=values["datadir"])
    entry = ttk.Entry(row, textvariable=directory, name="data_folder")
    entry.pack(side="left", fill="x", expand=True)

    def browse():
        selected = filedialog.askdirectory(parent=dialog, title="Choose the default data folder", initialdir=directory.get(), mustexist=True)
        if selected:
            directory.set(selected)

    browse_button = ttk.Button(row, text="Browse…", command=browse)
    browse_button.pack(side="left", padx=(8, 0))
    ttk.Label(frame, text="Default CSV separator").pack(anchor="w")
    choices = dict(DELIMITERS)
    current = next((name for name, value in choices.items() if value == values["csv_delimiter"]), None)
    if current is None:
        current = f"Current value ({values['csv_delimiter']!r})"
        choices[current] = values["csv_delimiter"]
    delimiter = tk.StringVar(dialog, value=current)
    picker = ttk.Combobox(frame, textvariable=delimiter, values=tuple(choices), state="readonly", width=24)
    picker.pack(anchor="w", pady=(5, 16))
    ttk.Label(frame, text="Saved for this workspace. New kernels and JupyterLab sessions use these defaults.\n"
              "Existing studies keep their data paths. Open kernels keep their current preferences.\n"
              "No session is restarted when you save.", wraplength=670).pack(anchor="w")
    error = tk.StringVar(dialog)
    message = ttk.Label(frame, textvariable=error, wraplength=670)
    message.pack(anchor="w", pady=(10, 0))
    saving = False

    def cancel(event=None):
        if not saving:
            dialog.destroy()

    def completed(problem=None):
        nonlocal saving
        if not dialog.winfo_exists():
            return
        saving = False
        if problem is None:
            dialog.destroy()
            return
        error.set(str(problem))
        for widget in (entry, browse_button, save_button, cancel_button):
            widget.configure(state="normal")
        picker.configure(state="readonly")

    def save():
        nonlocal saving
        if saving:
            return
        saving = True
        error.set("Validating and saving…")
        for widget in (entry, browse_button, picker, save_button, cancel_button):
            widget.configure(state="disabled")
        try:
            on_save({"datadir": directory.get(), "csv_delimiter": choices[delimiter.get()]}, values["revision"], completed)
        except Exception as exc:
            completed(exc)

    save_button = ttk.Button(actions, text="Save", style="Action.TButton", command=save)
    save_button.pack(side="right")
    cancel_button = ttk.Button(actions, text="Cancel", command=cancel)
    cancel_button.pack(side="right", padx=8)
    dialog.protocol("WM_DELETE_WINDOW", cancel)
    dialog.bind("<Escape>", cancel)
    entry.focus_set()
    dialog.wait_visibility()
    dialog.grab_set()
    return dialog
