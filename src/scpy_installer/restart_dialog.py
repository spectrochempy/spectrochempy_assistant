"""Require an explicit save policy before stopping the workspace's JupyterLab."""


def restart_choice_dialog(window, on_choice):
    import tkinter as tk
    from tkinter import ttk

    dialog = tk.Toplevel(window)
    dialog.title("Save your work before restarting")
    dialog.transient(window)
    dialog.geometry("760x340")
    dialog.minsize(700, 320)
    frame = ttk.Frame(dialog, padding=24)
    frame.pack(fill="both", expand=True)
    heading = ttk.Label(frame, text="Before restarting JupyterLab", style="Title.TLabel", wraplength=700)
    heading.pack(anchor="w")
    description = ttk.Label(frame, text="JupyterLab and its kernels will stop while the configuration is changed.\n"
              "Choose how to handle your open documents before continuing.\n\n"
              "Save and continue: request saving and wait for confirmation.\n"
              "I have saved - continue: trust your confirmation, without requesting a save.\n"
              "Any remaining unsaved edits may be lost. In-memory kernel variables are lost\n"
              "in both cases. Cancel lets you return to JupyterLab to save your work.",
              wraplength=700)
    description.pack(anchor="w", pady=12)
    frame.bind("<Configure>", lambda event: [label.configure(wraplength=max(200, event.width - 48)) for label in (heading, description)])
    actions = ttk.Frame(frame)
    actions.pack(fill="x", side="bottom", pady=(12, 0))
    finished = False

    def choose(value):
        nonlocal finished
        if finished:
            return
        finished = True
        dialog.destroy()
        on_choice(value)

    ttk.Button(actions, text="Save and continue", command=lambda: choose("save")).pack(side="left")
    ttk.Button(actions, text="I have saved - continue", command=lambda: choose("manual")).pack(side="left", padx=12)
    cancel = ttk.Button(actions, text="Cancel", command=lambda: choose(None))
    cancel.pack(side="right")
    dialog.protocol("WM_DELETE_WINDOW", lambda: choose(None))
    dialog.bind("<Escape>", lambda event: choose(None))
    dialog.wait_visibility()
    dialog.grab_set()
    cancel.focus_set()
    return dialog
