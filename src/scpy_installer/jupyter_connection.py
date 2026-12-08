"""Show a local Jupyter connection on demand without logging its credential."""

from urllib.parse import urlencode


def connection_link(server):
    port = server["port"]
    if not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("Invalid local JupyterLab port")
    url = f"http://127.0.0.1:{port}/lab"
    token = server.get("token")
    return url + "?" + urlencode({"token": token}) if token else url


def jupyter_connection_dialog(window, root, servers):
    import tkinter as tk
    from tkinter import ttk

    dialog = tk.Toplevel(window)
    dialog.title("JupyterLab connection")
    dialog.geometry("760x310")
    dialog.minsize(680, 290)
    dialog.transient(window)
    frame = ttk.Frame(dialog, padding=24)
    frame.pack(fill="both", expand=True)
    heading = ttk.Label(frame, text="Open JupyterLab in another browser", style="Title.TLabel", wraplength=680)
    heading.pack(anchor="w")
    workspace = ttk.Label(frame, text=f"Workspace: {root}", wraplength=680)
    workspace.pack(anchor="w", pady=(8, 12))
    selector = ttk.Combobox(frame, values=[f"127.0.0.1:{item['port']}" for item in servers], state="readonly")
    selector.pack(fill="x")
    link = tk.StringVar(dialog)
    hint = tk.StringVar(dialog)
    entry = ttk.Entry(frame, textvariable=link, state="readonly", name="jupyter_connection_link")
    entry.pack(fill="x", pady=(10, 8))
    explanation = ttk.Label(frame, textvariable=hint, wraplength=680)
    explanation.pack(anchor="w")
    frame.bind("<Configure>", lambda event: [label.configure(wraplength=max(200,event.width-48)) for label in (heading,workspace,explanation)])
    status = tk.StringVar(dialog)
    ttk.Label(frame, textvariable=status).pack(anchor="w", pady=8)
    actions = ttk.Frame(frame)
    actions.pack(fill="x", side="bottom")

    def selected(event=None):
        server = servers[selector.current()]
        link.set(connection_link(server))
        hint.set("Keep this token link private: it grants access to your local JupyterLab session." if server.get("token") else
                 "No token is needed. Enter your JupyterLab password in the other browser." if server.get("password") else
                 "Open this local address and follow JupyterLab's sign-in instructions if requested.")
        status.set("")

    def copy():
        try:
            window.clipboard_clear()
            window.clipboard_append(link.get())
            window.update_idletasks()
            status.set("Connection link copied.")
        except tk.TclError:
            status.set("Clipboard unavailable. Select the connection link and copy it manually.")

    ttk.Button(actions, text="Copy connection link", command=copy).pack(side="left")
    ttk.Button(actions, text="Close", command=dialog.destroy).pack(side="right")
    selector.bind("<<ComboboxSelected>>", selected)
    selector.current(0)
    selected()
    dialog.bind("<Escape>", lambda event: dialog.destroy())
    dialog.wait_visibility()
    dialog.grab_set()
    return dialog
