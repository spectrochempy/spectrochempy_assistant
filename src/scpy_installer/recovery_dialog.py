"""Choose an explicit restore point before replacing workspace software."""

from scpy_installer.recovery import list_snapshots


def recovery_dialog(window, root, on_restore):
    import tkinter as tk
    from tkinter import messagebox
    from tkinter import ttk

    snapshots = list_snapshots(root)
    dialog = tk.Toplevel(window)
    dialog.title("Restore previous software")
    dialog.transient(window)
    dialog.geometry("780x400")
    frame = ttk.Frame(dialog, padding=24)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Restore previous software", style="Title.TLabel").pack(anchor="w")
    ttk.Label(frame, text="Restore the software and its Jupyter configuration from before an update.\n"
              "Notebooks, data and account credentials are kept. Kernels will restart.", wraplength=700).pack(anchor="w", pady=12)
    choices = {f"{item['created'][:19]} UTC | {item['label']} | {item['id']}": item["id"] for item in snapshots}
    selection = tk.StringVar(value=next(iter(choices), "No restore points yet"))
    ttk.Combobox(frame, textvariable=selection, values=list(choices), state="readonly", width=95).pack(fill="x", pady=12)
    ttk.Label(frame, text="A restore point is created automatically before each plugin or connector update.\n"
              "Software copies use disk space and are retained locally under backups/.", wraplength=700).pack(anchor="w", pady=12)

    def accept():
        identifier = choices.get(selection.get())
        if identifier and messagebox.askyesno("Restore software", "Replace the current software with this restore point?\n\n"
                "Notebooks and data are kept. Account sign-in is not rewound.", parent=dialog):
            dialog.destroy()
            on_restore(identifier)

    actions = ttk.Frame(frame)
    actions.pack(fill="x", pady=12)
    ttk.Button(actions, text="Restore selected", command=accept, state="normal" if choices else "disabled").pack(side="right")
    ttk.Button(actions, text="Cancel", command=dialog.destroy).pack(side="right", padx=10)
    dialog.wait_visibility()
    dialog.grab_set()
    return dialog
