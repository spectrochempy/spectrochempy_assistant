"""The progress area stays readable even when the form needs scrolling."""

import gc
import json
import os
import sys
import time
import tkinter as tk

import pytest

from scpy_installer import app
from scpy_installer.app import graphical
from scpy_installer.core import KIND
from scpy_installer.core import MARKER

pytestmark = pytest.mark.skipif(sys.platform.startswith("linux") and not os.environ.get("DISPLAY"), reason="Tk needs a display")


@pytest.fixture(autouse=True)
def collect_old_tk_variables_on_main_thread():
    # These tests create successive Tcl interpreters while dashboard workers run.
    # Reclaim the previous interpreter's Python cycles before starting a worker.
    gc.collect()
    yield
    gc.collect()


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


def inspect_when(root, condition, inspect, timeout=30):
    # GUI/font construction can be slow on a busy display. Start the timeout
    # when the event loop begins, so it cannot expire before queued clicks run.
    deadline = None

    def poll():
        nonlocal deadline
        if deadline is None:
            deadline = time.monotonic() + timeout
        if condition() or time.monotonic() >= deadline:
            inspect()
        else:
            root.after(50, poll)

    root.after(50, poll)


def test_preferences_save_uses_selected_workspace_without_restart(tmp_path, monkeypatch):
    root = tk.Tk()
    monkeypatch.setattr(tk, "Tk", lambda **kwargs: root)
    monkeypatch.setattr(app, "default_root", lambda: tmp_path)
    (tmp_path / MARKER).write_text(json.dumps({"kind": KIND, "root": str(tmp_path), "id": "a" * 32, "status": "ready"}))
    monkeypatch.setattr(app, "inspect_extensions", lambda *args, **kwargs: {"packages": [], "plugins": [], "connectors": []})
    monkeypatch.setattr(app, "running_servers", lambda folder: [{"port": 8915}])
    monkeypatch.setattr(app, "apply_change", lambda *args, **kwargs: pytest.fail("Preferences must not restart JupyterLab"))
    monkeypatch.setattr(app, "read_preferences", lambda folder: {"datadir": str(tmp_path), "csv_delimiter": ",", "revision": "before"})
    calls = []
    monkeypatch.setattr(app, "save_preferences", lambda *args: calls.append(args))
    failures = []

    def open_preferences():
        next(w for w in descendants(root) if w.winfo_class() == "TButton" and w.cget("text") == "SpectroChemPy preferences…").invoke()

    def save():
        entry = next(w for w in descendants(root) if w.winfo_name() == "data_folder")
        entry.delete(0, "end")
        entry.insert(0, str(tmp_path / "new data"))
        next(w for w in descendants(entry.winfo_toplevel()) if w.winfo_class() == "TButton" and w.cget("text") == "Save").invoke()

    def inspect():
        try:
            assert calls == [(tmp_path, {"datadir": str(tmp_path / "new data"), "csv_delimiter": ","}, "before")]
            assert not any(w.winfo_name() == "data_folder" for w in descendants(root))
        except Exception as exc:
            failures.append(exc)
        finally:
            root.destroy()

    root.after(200, open_preferences)
    inspect_when(root, lambda: any(w.winfo_name() == "data_folder" for w in descendants(root)), save)
    inspect_when(root, lambda: bool(calls) and not any(w.winfo_name() == "data_folder" for w in descendants(root)), inspect)
    graphical()
    if failures:
        raise failures[0]


@pytest.mark.parametrize("management", [False, True])
@pytest.mark.parametrize("width,height", [(900, 760), (720, 600)])
def test_progress_log_and_actions_remain_visible(tmp_path, monkeypatch, width, height, management):
    monkeypatch.setattr(app, "default_root", lambda: tmp_path)
    if management:
        (tmp_path / MARKER).write_text(json.dumps({"kind": KIND, "root": str(tmp_path), "id": "a" * 32, "status": "ready"}))
    monkeypatch.setattr(app, "inspect_extensions", lambda *args, **kwargs: {"packages": [], "plugins": [], "connectors": []})
    monkeypatch.setattr(app, "running_servers", lambda root: [])
    root = tk.Tk()
    monkeypatch.setattr(tk, "Tk", lambda **kwargs: root)
    failures = []

    def inspect():
        try:
            root.geometry(f"{width}x{height}")
            root.update()
            widgets = list(descendants(root))
            log = next(widget for widget in widgets if widget.winfo_name() == "progress_log")
            status = next(widget for widget in widgets if widget.winfo_name() == "progress_status")
            assert log.winfo_viewable()
            assert log.winfo_height() >= 90
            assert log.winfo_rooty() >= status.winfo_rooty() + status.winfo_height()
            assert log.winfo_rooty() + log.winfo_height() <= root.winfo_rooty() + root.winfo_height()
            for widget in widgets:
                if widget.winfo_class() == "TButton" and widget.cget("text") in ({"Open SpectroChemPy Assistant", "Manage installed...", "Connect your AI...", "Restore previous software...", "New study...", "Open study..."} if management else {"Install"}):
                    assert widget.winfo_viewable()
                    assert widget.winfo_rooty() + widget.winfo_height() <= root.winfo_rooty() + root.winfo_height()
        except Exception as exc:
            failures.append(exc)
        finally:
            root.destroy()

    root.after(200, inspect)
    graphical()
    if failures:
        raise failures[0]


@pytest.mark.parametrize("choice", ["save", "manual", None])
def test_gui_routes_restart_confirmation_before_extension_change(tmp_path, monkeypatch, choice):
    root = tk.Tk()
    monkeypatch.setattr(tk, "Tk", lambda **kwargs: root)
    (tmp_path / MARKER).write_text(json.dumps({"kind": KIND, "root": str(tmp_path), "id": "a" * 32, "status": "ready"}))
    monkeypatch.setattr(app, "default_root", lambda: tmp_path)
    calls = []
    monkeypatch.setattr(app, "running_servers", lambda folder: [{"port": 8915}])
    monkeypatch.setattr(app, "restart_choice_dialog", lambda window, callback: callback(choice))
    monkeypatch.setattr(app, "connector_dialog", lambda window, folder, manifest, callback: callback(["codex"]))
    monkeypatch.setattr(app, "configure_existing", lambda folder, names, **kwargs: calls.append((folder, names)) or folder)

    def apply(folder, operation, servers, **kwargs):
        assert servers == [{"port": 8915}]
        assert kwargs["save_mode"] == choice
        return operation()

    monkeypatch.setattr(app, "apply_change", apply)
    failures = []

    def click():
        button = next(widget for widget in descendants(root) if widget.winfo_class() == "TButton" and widget.cget("text") == "Install AI connectors...")
        button.invoke()

    def inspect():
        try:
            assert calls == ([(tmp_path, ["codex"])] if choice else [])
            status = next(widget for widget in descendants(root) if widget.winfo_name() == "progress_status")
            message = root.getvar(status.cget("textvariable"))
            assert ("restarted" if choice else "cancelled") in message
        except Exception as exc:
            failures.append(exc)
        finally:
            root.destroy()

    root.after(100, click)
    inspect_when(root, lambda: ("restarted" if choice else "cancelled") in root.getvar(
        next(w for w in descendants(root) if w.winfo_name() == "progress_status").cget("textvariable")), inspect)
    graphical()
    if failures:
        raise failures[0]


def test_modes_show_only_their_own_actions(tmp_path, monkeypatch):
    root = tk.Tk()
    monkeypatch.setattr(tk, "Tk", lambda **kwargs: root)
    monkeypatch.setattr(app, "default_root", lambda: tmp_path)
    failures = []

    def inspect():
        try:
            root.update_idletasks()
            widgets = list(descendants(root))
            modes = {w.cget("text"): w for w in widgets if w.winfo_class() == "TRadiobutton"}
            buttons = {w.cget("text"): w for w in widgets if w.winfo_class() == "TButton"}
            assert buttons["Install"].winfo_viewable()
            assert not buttons["Manage installed..."].winfo_viewable()
            modes["Manage an existing workspace"].invoke()
            root.update_idletasks()
            assert not buttons["Install"].winfo_viewable()
            assert buttons["Manage installed..."].winfo_viewable()
            assert buttons["Manage installed..."].instate(["disabled"])
            assert buttons["Connect your AI..."].winfo_viewable()
            modes["Create a workspace"].invoke()
            root.update_idletasks()
            assert buttons["Install"].winfo_viewable()
            assert not buttons["Connect your AI..."].winfo_viewable()
        except Exception as exc:
            failures.append(exc)
        finally:
            root.destroy()

    root.after(250, inspect)
    graphical()
    if failures:
        raise failures[0]


def test_successful_creation_opens_management_dashboard(tmp_path, monkeypatch):
    root = tk.Tk()
    monkeypatch.setattr(tk, "Tk", lambda **kwargs: root)
    monkeypatch.setattr(app, "default_root", lambda: tmp_path)
    monkeypatch.setattr(app, "inspect_extensions", lambda *args, **kwargs: {"packages": [{"name": "SpectroChemPy", "version": "1.4.0"}, {"name": "jupyterlab", "version": "4.6.7"}], "plugins": [], "connectors": []})
    monkeypatch.setattr(app, "running_servers", lambda root: [])

    class Installer:
        def __init__(self, *args, **kwargs):
            pass

        def run(self):
            (tmp_path / MARKER).write_text(json.dumps({"kind": KIND, "root": str(tmp_path), "id": "a" * 32, "status": "ready"}))
            return tmp_path

    monkeypatch.setattr(app, "Installer", Installer)
    failures = []

    def click():
        next(w for w in descendants(root) if w.winfo_class() == "TButton" and w.cget("text") == "Install").invoke()

    def inspect():
        try:
            root.update_idletasks()
            buttons = {w.cget("text"): w for w in descendants(root) if w.winfo_class() == "TButton"}
            assert not buttons["Install"].winfo_viewable()
            assert buttons["Manage installed..."].winfo_viewable()
            assert buttons["Connect your AI..."].instate(["!disabled"])
            summary = next(w for w in descendants(root) if w.winfo_name() == "workspace_summary")
            assert "SpectroChemPy 1.4.0" in root.getvar(summary.cget("textvariable"))
            assert "JupyterLab closed" in root.getvar(summary.cget("textvariable"))
        except Exception as exc:
            failures.append(exc)
        finally:
            root.destroy()

    root.after(200, click)
    inspect_when(root, lambda: "SpectroChemPy 1.4.0" in root.getvar(next(w for w in descendants(root) if w.winfo_name() == "workspace_summary").cget("textvariable")), inspect)
    graphical()
    if failures:
        raise failures[0]


def test_new_study_action_creates_and_opens_without_extension_restart(tmp_path, monkeypatch):
    root = tk.Tk()
    monkeypatch.setattr(tk, "Tk", lambda **kwargs: root)
    monkeypatch.setattr(app, "default_root", lambda: tmp_path)
    (tmp_path / MARKER).write_text(json.dumps({"kind": KIND, "root": str(tmp_path), "id": "a" * 32, "status": "ready"}))
    monkeypatch.setattr(app, "inspect_extensions", lambda *args, **kwargs: {"packages": [], "plugins": [], "connectors": []})
    monkeypatch.setattr(app, "running_servers", lambda root: [])
    calls = []
    created = tmp_path / "workspace/studies/demo"
    monkeypatch.setattr(app, "study_dialog", lambda window, folder, callback: callback({"title": "Demo", "language": "fr", "data_dir": None, "link_data": True}, True))
    monkeypatch.setattr(app, "create_study", lambda folder, **kwargs: calls.append(("create", folder, kwargs["title"], kwargs["language"])) or created)
    monkeypatch.setattr(app, "open_study", lambda folder, selected, **kwargs: calls.append(("open", folder, selected)) or "http://127.0.0.1:8915/lab/tree/studies/demo/analysis.ipynb")
    monkeypatch.setattr(app, "apply_change", lambda *args, **kwargs: pytest.fail("Study creation must not restart JupyterLab"))
    failures = []

    def click():
        next(w for w in descendants(root) if w.winfo_class() == "TButton" and w.cget("text") == "New study...").invoke()

    def inspect():
        try:
            assert calls == [("create", tmp_path, "Demo", "fr"), ("open", tmp_path, created)]
            status = next(w for w in descendants(root) if w.winfo_name() == "progress_status")
            assert "ready" in root.getvar(status.cget("textvariable"))
        except Exception as exc:
            failures.append(exc)
        finally:
            root.destroy()

    root.after(200, click)
    inspect_when(root, lambda: len(calls) == 2, inspect)
    graphical()
    if failures:
        raise failures[0]


def test_open_study_action_selects_valid_study_and_reuses_jupyter(tmp_path, monkeypatch):
    from scpy_installer import studies
    from scpy_installer.study_files import create_study_files

    root = tk.Tk()
    monkeypatch.setattr(tk, "Tk", lambda **kwargs: root)
    monkeypatch.setattr(app, "default_root", lambda: tmp_path)
    (tmp_path / "workspace").mkdir()
    (tmp_path / MARKER).write_text(json.dumps({"kind": KIND, "root": str(tmp_path), "id": "a" * 32, "status": "ready"}))
    folder = create_study_files(tmp_path / "workspace", "Open me", [])
    original = (folder / f"{folder.name}.ipynb").read_bytes()
    monkeypatch.setattr(app, "inspect_extensions", lambda *args, **kwargs: {"packages": [], "plugins": [], "connectors": []})
    server = [{"port": 8915, "token": "test-secret"}]
    monkeypatch.setattr(app, "running_servers", lambda root: server)
    monkeypatch.setattr("scpy_installer.restart.running_servers", lambda root: server)
    monkeypatch.setattr("scpy_installer.core.launch", lambda *args, **kwargs: pytest.fail("Reuse the existing server"))
    monkeypatch.setattr(app, "apply_change", lambda *args, **kwargs: pytest.fail("Opening a study must not restart JupyterLab"))
    calls = []
    monkeypatch.setattr(studies.webbrowser, "open", calls.append)
    failures = []

    def click():
        next(w for w in descendants(root) if w.winfo_class() == "TButton" and w.cget("text") == "Open study...").invoke()
        tree = next(w for w in descendants(root) if w.winfo_name() == "study_choices")
        tree.selection_set("0")
        root.update()
        next(w for w in descendants(tree.winfo_toplevel()) if w.winfo_class() == "TButton" and w.cget("text") == "Open study").invoke()

    def inspect():
        try:
            assert calls == ["http://127.0.0.1:8915/lab/tree/studies/open-me/open-me.ipynb?token=test-secret"]
            assert (folder / f"{folder.name}.ipynb").read_bytes() == original
            status = next(w for w in descendants(root) if w.winfo_name() == "progress_status")
            assert "ready" in root.getvar(status.cget("textvariable"))
        except Exception as exc:
            failures.append(exc)
        finally:
            root.destroy()

    root.after(200, click)
    inspect_when(root, lambda: bool(calls) and "ready" in root.getvar(next(w for w in descendants(root) if w.winfo_name() == "progress_status").cget("textvariable")), inspect)
    graphical()
    if failures:
        raise failures[0]
