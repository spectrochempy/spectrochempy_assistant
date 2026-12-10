"""Preference publication preserves live configuration until validation succeeds."""

import json

import pytest

from scpy_installer import core, preferences as prefs


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    root = tmp_path / "installation"
    root.mkdir()
    (root / core.MARKER).write_text(json.dumps({"kind": core.KIND, "id": "a" * 32, "root": str(root), "status": "ready"}))
    folder = root / "config/spectrochempy"
    folder.mkdir(parents=True)
    data = root / "existing data"
    data.mkdir()
    path = folder / prefs.FILENAME
    path.write_text(json.dumps({"GeneralPreferences": {"datadir": str(data), "csv_delimiter": ",", "unrelated": "keep"}, "AnotherSection": {"value": 4}}))
    defaults = {"datadir": str(data), "csv_delimiter": ","}

    def public_api(root, stage, values=None):
        path = stage / prefs.FILENAME
        content = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        general = content.setdefault("GeneralPreferences", {})
        if values:
            general.update(values)
            path.write_text(json.dumps(content), encoding="utf-8")
        return {key: general.get(key, value) for key, value in defaults.items()}

    monkeypatch.setattr(prefs, "_probe", public_api)
    return root, path


def test_read_and_noop_leave_original_bytes_unchanged(workspace):
    root, path = workspace
    before = path.read_bytes()
    result = prefs.read_preferences(root)
    prefs.save_preferences(root, {key: result[key] for key in ("datadir", "csv_delimiter")}, result["revision"])
    assert path.read_bytes() == before
    assert not list((root / "config").glob(".preferences-*"))


def test_save_preserves_unrelated_preferences_and_study(workspace):
    root, path = workspace
    notebook = root / "study.ipynb"
    notebook.write_bytes(b"unique notebook")
    data = root / "new données"
    data.mkdir()
    result = prefs.read_preferences(root)
    prefs.save_preferences(root, {"datadir": str(data), "csv_delimiter": ";"}, result["revision"])
    assert prefs.read_preferences(root)["datadir"] == str(data)
    assert json.loads(path.read_text(encoding="utf-8")) == {"GeneralPreferences": {"datadir": str(data), "csv_delimiter": ";", "unrelated": "keep"}, "AnotherSection": {"value": 4}}
    assert notebook.read_bytes() == b"unique notebook"


def test_failed_persistence_never_publishes_partial_values(workspace, monkeypatch):
    root, path = workspace
    result = prefs.read_preferences(root)
    before = path.read_bytes()
    original = prefs._probe
    monkeypatch.setattr(prefs, "_probe", lambda root, stage, values=None: original(root, stage))
    with pytest.raises(ValueError, match="persist"):
        prefs.save_preferences(root, {"datadir": result["datadir"], "csv_delimiter": ";"}, result["revision"])
    assert path.read_bytes() == before


def test_conflicting_kernel_edit_is_preserved(workspace, monkeypatch):
    root, path = workspace
    result = prefs.read_preferences(root)
    original = prefs._probe

    def concurrent(root, stage, values=None):
        if values:
            path.write_text('{"GeneralPreferences": {"csv_delimiter": " "}}')
        return original(root, stage, values)

    monkeypatch.setattr(prefs, "_probe", concurrent)
    with pytest.raises(ValueError, match="changed while saving"):
        prefs.save_preferences(root, {"datadir": result["datadir"], "csv_delimiter": ";"}, result["revision"])
    assert json.loads(path.read_text())["GeneralPreferences"]["csv_delimiter"] == " "
    with pytest.raises(ValueError, match="since this window"):
        prefs.save_preferences(root, {"datadir": result["datadir"], "csv_delimiter": ";"}, result["revision"])


@pytest.mark.parametrize("directory", ["", "relative/path", "/nonexistent-folder-for-scpy-tests"])
def test_invalid_folder_does_not_change_config(workspace, directory):
    root, path = workspace
    before = path.read_bytes()
    result = prefs.read_preferences(root)
    with pytest.raises(ValueError):
        prefs.save_preferences(root, {"datadir": directory, "csv_delimiter": ";"}, result["revision"])
    assert path.read_bytes() == before


def test_invalid_configuration_and_operation_lock_are_preserved(workspace):
    root, path = workspace
    lock = root / ".connectors-install.lock"
    lock.mkdir()
    with pytest.raises(ValueError, match="Another workspace operation"):
        prefs.read_preferences(root)
    assert lock.is_dir()
    lock.rmdir()
    path.write_text("malformed json")
    with pytest.raises(ValueError):
        prefs.read_preferences(root)
    assert path.read_text() == "malformed json"
    assert not lock.exists()


def test_symlink_config_is_not_followed(workspace, tmp_path):
    root, path = workspace
    outside = tmp_path / "outside.json"
    outside.write_bytes(path.read_bytes())
    path.unlink()
    try:
        path.symlink_to(outside)
    except OSError:
        pytest.skip("This platform does not allow test symlinks")
    with pytest.raises(ValueError, match="symbolic link"):
        prefs.read_preferences(root)


def test_probe_uses_private_python_and_isolated_paths(tmp_path, monkeypatch):
    from types import SimpleNamespace

    def run(command, **kwargs):
        assert command[0] == str(prefs.python_path(tmp_path))
        assert "-I" in command
        assert kwargs["env"]["SCP_CONFIG_HOME"] == str(tmp_path)
        assert kwargs["env"]["DOC_BUILDING"] == "1"
        assert json.loads(kwargs["input"]) == {"csv_delimiter": ";"}
        return SimpleNamespace(returncode=0, stdout=prefs.PREFIX + json.dumps({"datadir": str(tmp_path), "csv_delimiter": ";"}), stderr="")

    monkeypatch.setattr(prefs.subprocess, "run", run)
    assert prefs._probe(tmp_path, tmp_path, {"csv_delimiter": ";"})["csv_delimiter"] == ";"
