"""Choose scientific channels independently, with clear installed/available versions."""

from scpy_installer.scientific_updates import SOURCES, policies


def scientific_dialog(window, root, manifest, inventory, status, on_apply, on_check, on_other):
    import tkinter as tk
    from tkinter import ttk

    dialog = tk.Toplevel(window)
    dialog.title("Scientific software")
    dialog.transient(window)
    dialog.geometry("1000x700")
    dialog.minsize(760, 550)
    outer = ttk.Frame(dialog, padding=22)
    outer.pack(fill="both", expand=True)
    actions = ttk.Frame(outer)
    actions.pack(side="bottom", fill="x", pady=(18, 0))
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

    frame.bind("<Configure>", resize, add="+")
    viewport.bind("<Configure>", resize)
    ttk.Label(frame, text="Scientific software", style="Title.TLabel").pack(anchor="w")
    ttk.Label(frame, text=str(root), wraplength=900).pack(anchor="w", pady=(6, 12))
    help_text = ttk.Label(
        frame,
        text="Stable: latest published release. RC: latest published release candidate.\n"
        "Latest: current official master commit, updated by default at configurator startup.\n"
        "Pinned: keep an exact published version. Select the components you want to change.",
        wraplength=900,
    )
    help_text.pack(anchor="w", pady=(0, 14))
    table = ttk.Frame(frame)
    table.pack(fill="x")
    for index, title in enumerate(
        ("Component", "Installed", "Channel", "Pinned version", "Available")
    ):
        ttk.Label(table, text=title, font="TkHeadingFont").grid(
            row=0, column=index, sticky="w", padx=5, pady=5
        )
    table.columnconfigure(4, weight=1)
    installed = {
        item["name"].lower().replace("_", "-"): item["version"] for item in inventory["packages"]
    }
    saved = policies(manifest)
    available = {row["package"]: row for row in status.get("components", [])}
    choices = {}
    labels = {"Stable": "stable", "RC": "rc", "Latest (master)": "latest", "Pinned": "pinned"}
    reverse = {value: key for key, value in labels.items()}
    for row, (name, info) in enumerate(SOURCES.items(), 1):
        selected = tk.BooleanVar(dialog, value=name in status.get("requested", {}))
        value = {
            **saved.get(name, {"channel": "stable"}),
            **status.get("requested", {}).get(name, {}),
        }
        channel = tk.StringVar(dialog, value=reverse[value["channel"]])
        version = tk.StringVar(dialog, value=value.get("version", installed.get(name, "")))
        choices[name] = (selected, channel, version)
        ttk.Checkbutton(table, text=info["title"], variable=selected).grid(
            row=row, column=0, sticky="w", padx=5, pady=7
        )
        current = installed.get(name, "Not installed")
        if value.get("revision"):
            current += "\n@ " + value["revision"][:10]
        ttk.Label(table, text=current).grid(row=row, column=1, sticky="w", padx=5)
        picker = ttk.Combobox(
            table, textvariable=channel, values=tuple(labels), state="readonly", width=17
        )
        picker.grid(row=row, column=2, sticky="ew", padx=5)
        exact = ttk.Entry(table, textvariable=version, width=14)
        exact.grid(row=row, column=3, sticky="ew", padx=5)
        exact.configure(state="normal" if value["channel"] == "pinned" else "disabled")
        result = available.get(name, {})
        text = result.get("available", "Not checked") if not result.get("error") else "Unavailable"
        label = ttk.Label(table, text=text, wraplength=200)
        label.grid(row=row, column=4, sticky="w", padx=5)

        def changed(event=None, selected=selected, channel=channel, exact=exact, label=label):
            selected.set(True)
            exact.configure(state="normal" if labels[channel.get()] == "pinned" else "disabled")
            label.configure(text="Checked when applying")

        picker.bind("<<ComboboxSelected>>", changed)
        exact.bind("<KeyRelease>", lambda event, selected=selected: selected.set(True))
    automatic = tk.BooleanVar(dialog, value=manifest.get("auto_update_latest", True))
    ttk.Checkbutton(
        frame,
        text="Automatically update Latest components when the configurator starts",
        variable=automatic,
    ).pack(anchor="w", pady=(18, 8))
    note = ttk.Label(
        frame,
        text="Only selected components change. A plugin update never silently upgrades SpectroChemPy.\n"
        "A verified software restore point is created before replacement. Studies and data stay unchanged.\n"
        "Open JupyterLab sessions require your save/restart choice before updating.",
        wraplength=900,
    )
    note.pack(anchor="w")
    frame.bind(
        "<Configure>",
        lambda event: [
            widget.configure(wraplength=max(300, event.width - 8)) for widget in (help_text, note)
        ],
        add="+",
    )

    def selections():
        return {
            name: {
                "channel": labels[channel.get()],
                **({"version": version.get().strip()} if labels[channel.get()] == "pinned" else {}),
            }
            for name, (enabled, channel, version) in choices.items()
            if enabled.get()
        }

    def apply():
        values = selections()
        dialog.destroy()
        on_apply(values, automatic.get())

    def check():
        values = selections()
        dialog.destroy()
        on_check(values or None, automatic.get())

    ttk.Button(actions, text="Save and apply", style="Action.TButton", command=apply).pack(
        side="right"
    )
    ttk.Button(actions, text="Cancel", command=dialog.destroy).pack(side="right", padx=8)
    ttk.Button(actions, text="Check versions", command=check).pack(side="left")
    ttk.Button(actions, text="Other plugins…", command=lambda: [dialog.destroy(), on_other()]).pack(
        side="left", padx=8
    )
    dialog.bind("<Escape>", lambda event: dialog.destroy())
    dialog.wait_visibility()
    dialog.grab_set()
    return dialog
