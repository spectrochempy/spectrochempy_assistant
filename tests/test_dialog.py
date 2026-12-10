"""Exercise connector choices without installing agents or signing into accounts."""

import gc
import os
import sys
import time
import tkinter as tk
from tkinter import font

import pytest

from scpy_installer import connection
from scpy_installer import recovery_dialog
from scpy_installer.app import configure_fonts
from scpy_installer.app import connector_dialog
from scpy_installer.branding import hero
from scpy_installer.management_dialog import management_dialog
from scpy_installer.management_dialog import startup_dialog
from scpy_installer.plugin_dialog import plugin_dialog
from scpy_installer.preferences_dialog import preferences_dialog
from scpy_installer.restart_dialog import restart_choice_dialog
from scpy_installer.study_dialog import study_dialog
from scpy_installer.study_picker import study_picker

pytestmark = pytest.mark.skipif(sys.platform.startswith("linux") and not os.environ.get("DISPLAY"), reason="Tk needs a display")


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


@pytest.fixture(scope="module")
def dialog_root():
    # Dialogs in the application share one Tcl interpreter. Repeatedly creating
    # interpreters also triggers intermittent Tcl initialization failures on Windows.
    gc.collect()
    root = tk.Tk()
    yield root
    root.destroy()
    gc.collect()


@pytest.fixture
def window(dialog_root):
    root = dialog_root
    root.geometry("200x200")
    root.deiconify()
    root.update()
    yield root
    for child in root.winfo_children():
        child.destroy()
    for timer in root.tk.splitlist(root.tk.call("after", "info")):
        root.tk.call("after", "cancel", timer)
    root.update_idletasks()
    gc.collect()


def test_preferences_cancel_and_failed_save_preserve_edits(window, tmp_path):
    calls = []
    values = {"datadir": str(tmp_path), "csv_delimiter": ",", "revision": "original"}
    dialog = preferences_dialog(window, tmp_path, values, lambda *args: calls.append(args))
    entry = next(w for w in descendants(dialog) if w.winfo_name() == "data_folder")
    entry.delete(0, "end")
    entry.insert(0, str(tmp_path / "edited"))
    buttons = {w.cget("text"): w for w in descendants(dialog) if w.winfo_class() == "TButton"}
    buttons["Cancel"].invoke()
    assert not calls
    assert not dialog.winfo_exists()
    dialog = preferences_dialog(window, tmp_path, values, lambda *args: calls.append(args))
    entry = next(w for w in descendants(dialog) if w.winfo_name() == "data_folder")
    entry.delete(0, "end")
    entry.insert(0, str(tmp_path / "edited"))
    buttons = {w.cget("text"): w for w in descendants(dialog) if w.winfo_class() == "TButton"}
    buttons["Save"].invoke()
    assert calls[0][:2] == ({"datadir": str(tmp_path / "edited"), "csv_delimiter": ","}, "original")
    assert buttons["Save"].instate(["disabled"])
    calls[0][2]("Folder not readable")
    assert entry.get() == str(tmp_path / "edited")
    assert buttons["Save"].instate(["!disabled"])
    calls[0][2]()
    assert not dialog.winfo_exists()


@pytest.fixture
def study_workspace(tmp_path):
    import json
    from scpy_installer.core import KIND, MARKER

    (tmp_path / "workspace").mkdir()
    (tmp_path / MARKER).write_text(json.dumps({"kind": KIND, "id": "a" * 32, "root": str(tmp_path), "status": "ready"}))
    return tmp_path


@pytest.mark.parametrize("action", ["click", "tree_return", "button_return"])
def test_study_picker_opens_selected_recognized_study(window, study_workspace, action):
    from scpy_installer.study_files import create_study_files

    first = create_study_files(study_workspace / "workspace", "First study", [])
    second = create_study_files(study_workspace / "workspace", "Second study", [])
    calls = []
    dialog = study_picker(window, study_workspace, calls.append, lambda: pytest.fail("Must not create a study"))
    tree = next(widget for widget in descendants(dialog) if widget.winfo_class() == "Treeview")
    button = next(widget for widget in descendants(dialog) if widget.winfo_class() == "TButton" and widget.cget("text") == "Open study")
    assert button.instate(["disabled"])
    assert [tree.item(item, "values")[0] for item in tree.get_children()] == ["First study", "Second study"]
    tree.selection_set("1")
    window.update()
    assert button.instate(["!disabled"])
    if action == "click":
        button.invoke()
    else:
        target = tree if action == "tree_return" else button
        target.focus_force()
        window.update()
        target.event_generate("<Return>")
        window.update()
    assert calls == [second]
    assert (first / "first-study.ipynb").is_file()
    assert not dialog.winfo_exists()


@pytest.mark.parametrize("button_name,expected", [("Cancel", []), ("New study...", ["create"])])
def test_study_picker_return_respects_focused_button(window, study_workspace, button_name, expected):
    from scpy_installer.study_files import create_study_files

    create_study_files(study_workspace / "workspace", "Selected", [])
    calls = []
    dialog = study_picker(window, study_workspace, lambda folder: calls.append("open"), lambda: calls.append("create"))
    tree = next(widget for widget in descendants(dialog) if widget.winfo_class() == "Treeview")
    tree.selection_set("0")
    button = next(widget for widget in descendants(dialog) if widget.winfo_class() == "TButton" and widget.cget("text") == button_name)
    button.focus_force()
    window.update()
    assert dialog.focus_get() == button
    button.event_generate("<Return>")
    window.update()
    assert calls == expected
    assert not dialog.winfo_exists()


def test_empty_study_picker_can_create_or_cancel_without_launch(window, study_workspace):
    calls = []
    dialog = study_picker(window, study_workspace, lambda folder: pytest.fail("Must not launch"), lambda: calls.append("create"))
    buttons = {widget.cget("text"): widget for widget in descendants(dialog) if widget.winfo_class() == "TButton"}
    assert buttons["Open study"].instate(["disabled"])
    buttons["Cancel"].invoke()
    assert calls == []
    dialog = study_picker(window, study_workspace, lambda folder: pytest.fail("Must not launch"), lambda: calls.append("create"))
    next(widget for widget in descendants(dialog) if widget.winfo_class() == "TButton" and widget.cget("text") == "New study...").invoke()
    assert calls == ["create"]


def test_study_picker_revalidates_before_opening(window, study_workspace, monkeypatch):
    from scpy_installer.study_files import create_study_files

    folder = create_study_files(study_workspace / "workspace", "Gone", [])
    messages = []
    monkeypatch.setattr("tkinter.messagebox.showerror", lambda *args, **kwargs: messages.append(args))
    dialog = study_picker(window, study_workspace, lambda folder: pytest.fail("Must not launch"), lambda: None)
    tree = next(widget for widget in descendants(dialog) if widget.winfo_class() == "Treeview")
    tree.selection_set("0")
    window.update()
    (folder / f"{folder.name}.ipynb").unlink()
    next(widget for widget in descendants(dialog) if widget.winfo_class() == "TButton" and widget.cget("text") == "Open study").invoke()
    assert messages and "no longer available" in messages[0][1]
    assert dialog.winfo_exists()


def test_dialog_installs_only_new_selected_connectors(window, tmp_path):
    selected = []
    dialog = connector_dialog(window, tmp_path, {"connectors": ["codex"]}, selected.append)
    widgets = list(descendants(dialog))
    buttons = {widget.cget("text"): widget for widget in widgets if widget.winfo_class() in {"TButton", "TCheckbutton"}}
    assert buttons["Codex (installed)"].instate(["disabled"])
    assert buttons["Install selected"].instate(["disabled"])
    buttons["Claude Code"].invoke()
    buttons["Mistral Vibe"].invoke()
    assert buttons["Install selected"].instate(["!disabled"])
    buttons["Install selected"].invoke()
    assert selected == [["claude", "mistral"]]
    assert not dialog.winfo_exists()


def test_cancelling_dialog_does_not_install(window, tmp_path):
    selected = []
    dialog = connector_dialog(window, tmp_path, {}, selected.append)
    buttons = {widget.cget("text"): widget for widget in descendants(dialog) if widget.winfo_class() == "TButton"}
    buttons["Cancel"].invoke()
    assert selected == []


def test_interface_font_is_proportional_and_matches_available_family(window):
    fonts = configure_fonts(window, font)
    assert not fonts["body"].metrics("fixed")
    available = {name.casefold() for name in font.families(window)}
    assert fonts["body"].actual("family").casefold() in available


def test_scientific_plugins_dialog_passes_official_and_external_choices(window, tmp_path):
    selected = []
    dialog = plugin_dialog(window, tmp_path, {}, lambda official, external: selected.append((official, external)))
    widgets = list(descendants(dialog))
    install = next(widget for widget in widgets if widget.winfo_class() == "TButton" and widget.cget("text") == "Install selected")
    assert install.instate(["disabled"])
    next(widget for widget in widgets if widget.winfo_class() == "TCheckbutton" and widget.cget("text").startswith("IRIS -")).invoke()
    entry = next(widget for widget in widgets if widget.winfo_class() == "TEntry")
    entry.insert(0, "my-scp-plugin==1.0")
    install.invoke()
    assert selected == [(["iris"], ["my-scp-plugin==1.0"])]


def test_management_list_shows_live_versions_and_targets_only_selected_plugin(window, tmp_path):
    selected = []
    dialog = management_dialog(window, tmp_path, {"plugins": [{"id": "my-plugin", "name": "Demo", "version": "2.0", "source": "PyPI"}], "connectors": []}, lambda *args: selected.append(args))
    widgets = list(descendants(dialog))
    tree = next(widget for widget in widgets if widget.winfo_class() == "Treeview")
    assert tree.item("0", "values") == ("Demo", "2.0", "PyPI")
    tree.selection_set("0")
    tree.event_generate("<<TreeviewSelect>>")
    window.update()
    button = next(widget for widget in widgets if widget.winfo_class() == "TButton" and widget.cget("text") == "Update selected")
    button.invoke()
    assert selected == [("plugins", "my-plugin", "update", None)]


def test_startup_dialog_is_visible_with_explicit_message(window):
    dialog = startup_dialog(window)
    window.update()
    assert dialog.winfo_viewable()
    assert any(widget.winfo_class() == "TLabel" and widget.cget("text") == "Starting JupyterLab..." for widget in descendants(dialog))
    dialog.destroy()


def test_documentation_header_has_logo_and_tagline(window):
    fonts = configure_fonts(window, font)
    header = hero(window, fonts)
    header.pack(fill="x")
    window.geometry("900x200")
    window.update()
    texts = [header.itemcget(item, "text") for item in header.find_all() if header.type(item) == "text"]
    assert "SpectroChemPy Assistant" in texts
    assert "Turn spectra into understanding." in texts
    assert header.logo.width() == 75
    assert header.brand.cget("size") > fonts["title"].cget("size")


def test_management_action_uses_selected_connector_tab(window, tmp_path):
    selected = []
    data = {"plugins": [{"id": "my-plugin", "name": "Demo", "version": "1", "source": "PyPI"}],
            "connectors": [{"id": "codex", "name": "Codex", "version": "2", "source": "Private workspace"}]}
    dialog = management_dialog(window, tmp_path, data, lambda *args: selected.append(args))
    widgets = list(descendants(dialog))
    tabs = next(widget for widget in widgets if widget.winfo_class() == "TNotebook")
    tabs.select(1)
    trees = [widget for widget in widgets if widget.winfo_class() == "Treeview"]
    trees[1].selection_set("0")
    trees[1].event_generate("<<TreeviewSelect>>")
    window.update()
    next(widget for widget in widgets if widget.winfo_class() == "TButton" and widget.cget("text") == "Update selected").invoke()
    assert selected == [("connectors", "codex", "update", None)]


def test_cancelling_individual_uninstall_keeps_dialog_and_component(window, tmp_path, monkeypatch):
    selected = []
    dialog = management_dialog(window, tmp_path, {"plugins": [{"id": "demo", "name": "Demo", "version": "1", "source": "PyPI"}], "connectors": []}, lambda *args: selected.append(args))
    widgets = list(descendants(dialog))
    tree = next(widget for widget in widgets if widget.winfo_class() == "Treeview")
    tree.selection_set("0")
    tree.event_generate("<<TreeviewSelect>>")
    window.update()
    monkeypatch.setattr("tkinter.messagebox.askyesno", lambda *args, **kwargs: False)
    next(widget for widget in widgets if widget.winfo_class() == "TButton" and widget.cget("text") == "Uninstall selected...").invoke()
    assert selected == []
    assert dialog.winfo_exists()
    dialog.destroy()


def test_ai_guide_uses_selected_private_agent_and_opens_no_model(window, tmp_path, monkeypatch):
    monkeypatch.setattr(connection, "connector_state", lambda root: {"agents": ["codex", "claude"]})
    monkeypatch.setattr(connection, "login_command", lambda root, agent: ["/private/python", "/private/start.py", "--agent-login", agent])
    calls = []
    monkeypatch.setattr(connection, "start_login", lambda root, agent: calls.append((root, agent)))
    dialog = connection.connection_dialog(window, tmp_path)
    picker = next(w for w in descendants(dialog) if w.winfo_class() == "TCombobox")
    picker.set("claude")
    picker.event_generate("<<ComboboxSelected>>")
    window.update()
    buttons = {w.cget("text"): w for w in descendants(dialog) if w.winfo_class() == "TButton"}
    buttons["Sign in..."].invoke()
    assert calls == [(tmp_path, "claude")]
    buttons["Copy command"].invoke()
    expected = "'--agent-login' 'claude'" if os.name == "nt" else "--agent-login claude"
    assert window.clipboard_get().endswith(expected)
    dialog.destroy()


@pytest.mark.parametrize("confirmed", [True, False])
def test_recovery_dialog_requires_explicit_restore_selection(window, tmp_path, monkeypatch, confirmed):
    monkeypatch.setattr(recovery_dialog, "list_snapshots", lambda root: [{"id": "restore-id", "label": "Before demo update", "created": "2026-12-08T10:00:00+00:00"}])
    monkeypatch.setattr("tkinter.messagebox.askyesno", lambda *args, **kwargs: confirmed)
    calls = []
    dialog = recovery_dialog.recovery_dialog(window, tmp_path, calls.append)
    button = next(w for w in descendants(dialog) if w.winfo_class() == "TButton" and w.cget("text") == "Restore selected")
    button.invoke()
    assert calls == (["restore-id"] if confirmed else [])
    if not confirmed:
        assert dialog.winfo_exists()
        dialog.destroy()


def test_new_study_dialog_collects_language_data_and_open_choice(window, tmp_path, monkeypatch):
    monkeypatch.setattr("tkinter.filedialog.askdirectory", lambda **kwargs: str(tmp_path / "external data"))
    calls = []
    dialog = study_dialog(window, tmp_path, lambda values, opened: calls.append((values, opened)))
    widgets = list(descendants(dialog))
    next(w for w in widgets if w.winfo_name() == "study_title").insert(0, "My spectra")
    next(w for w in widgets if w.winfo_name() == "study_language").set("Français")
    next(w for w in widgets if w.winfo_class() == "TRadiobutton" and w.cget("text").startswith("Use an existing")).invoke()
    next(w for w in widgets if w.winfo_class() == "TButton" and w.cget("text") == "Browse...").invoke()
    next(w for w in widgets if w.winfo_class() == "TCheckbutton" and w.cget("text").startswith("Open the study")).invoke()
    next(w for w in widgets if w.winfo_class() == "TButton" and w.cget("text") == "Create study").invoke()
    assert calls == [({"title": "My spectra", "language": "fr", "data_dir": tmp_path / "external data", "link_data": True}, False)]


def test_new_study_dialog_cancel_creates_nothing(window, tmp_path):
    calls = []
    dialog = study_dialog(window, tmp_path, lambda *args: calls.append(args))
    button = next(w for w in descendants(dialog) if w.winfo_class() == "TButton" and w.cget("text") == "Cancel")
    button.invoke()
    assert calls == []
    assert not (tmp_path / "workspace").exists()


@pytest.mark.parametrize("label,value", [("Save and continue", "save"), ("I have saved - continue", "manual"), ("Cancel", None)])
def test_restart_choice_dialog_routes_each_explicit_action(window, label, value):
    calls = []
    dialog = restart_choice_dialog(window, calls.append)
    widgets = list(descendants(dialog))
    button = next(w for w in widgets if w.winfo_class() == "TButton" and w.cget("text") == label)
    assert calls == []
    button.invoke()
    assert calls == [value]
    assert not dialog.winfo_exists()


def test_restart_choice_dialog_window_close_is_cancel(window):
    calls = []
    dialog = restart_choice_dialog(window, calls.append)
    window.tk.eval(dialog.protocol("WM_DELETE_WINDOW"))
    assert calls == [None]


def test_restart_choice_dialog_escape_is_cancel(window):
    calls = []
    dialog = restart_choice_dialog(window, calls.append)
    dialog.focus_force()
    deadline = time.monotonic() + 5
    focused = None
    while time.monotonic() < deadline:
        window.update()
        focused = dialog.focus_get()
        if focused is not None and focused.winfo_toplevel() == dialog:
            break
        time.sleep(.01)
    assert focused is not None and focused.winfo_toplevel() == dialog, 'The test display did not grant keyboard focus'
    dialog.event_generate("<Escape>", when="tail")
    window.update()
    assert calls == [None]


@pytest.mark.parametrize("width,height", [(760, 340), (700, 320)])
def test_restart_choice_dialog_buttons_and_message_are_not_clipped(window, width, height):
    dialog = restart_choice_dialog(window, lambda value: None)
    dialog.geometry(f"{width}x{height}")
    window.update()
    for widget in descendants(dialog):
        if widget.winfo_class() in {"TButton", "TLabel"}:
            assert widget.winfo_viewable()
            assert widget.winfo_height() >= widget.winfo_reqheight()
            assert widget.winfo_rootx() >= dialog.winfo_rootx()
            assert widget.winfo_rootx() + widget.winfo_width() <= dialog.winfo_rootx() + dialog.winfo_width()
    dialog.destroy()


@pytest.mark.parametrize('password',[False,True])
def test_jupyter_connection_dialog_copies_token_link_or_plain_password_link(window,tmp_path,monkeypatch,password):
    from scpy_installer.jupyter_connection import jupyter_connection_dialog
    copied = []
    monkeypatch.setattr(window,'clipboard_clear',lambda:None)
    monkeypatch.setattr(window,'clipboard_append',copied.append)
    token = '' if password else 'demo-token-for-copy'
    dialog = jupyter_connection_dialog(window,tmp_path,[{'port':8890,'token':token,'password':password}])
    entry = next(w for w in descendants(dialog) if w.winfo_name() == 'jupyter_connection_link')
    expected = 'http://127.0.0.1:8890/lab' + ('' if password else '?token='+token)
    assert entry.get() == expected
    button = next(w for w in descendants(dialog) if w.winfo_class() == 'TButton' and w.cget('text') == 'Copy connection link')
    button.invoke()
    assert copied == [expected]
    for width,height in [(760,310),(680,290)]:
        dialog.geometry(f'{width}x{height}')
        window.update()
        for widget in descendants(dialog):
            if widget.winfo_class() in {'TButton','TEntry','TLabel'}:
                assert widget.winfo_viewable()
                assert widget.winfo_rootx()+widget.winfo_width() <= dialog.winfo_rootx()+dialog.winfo_width()
    dialog.destroy()
