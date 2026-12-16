"""Preference publication preserves live configuration until validation succeeds."""

import json
import os
from pathlib import Path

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


def test_other_configuration_inputs_are_staged_and_revision_checked(workspace, monkeypatch):
    root, path = workspace
    python_config = path.parent / "GeneralPreferences.py"
    python_config.write_text("c = get_config()\n")
    other_config = path.parent / "Baseline.json"
    other_config.write_text('{"Baseline": {}}')
    original = prefs._probe

    def probe(root, stage, values=None):
        assert (stage / python_config.name).is_file()
        assert (stage / other_config.name).read_bytes() == other_config.read_bytes()
        return original(root, stage, values)

    monkeypatch.setattr(prefs, "_probe", probe)
    result = prefs.read_preferences(root)
    python_config.write_text("c = get_config()\n# changed externally\n")
    with pytest.raises(ValueError, match="since this window"):
        prefs.save_preferences(root, {"datadir": result["datadir"], "csv_delimiter": ";"}, result["revision"])


@pytest.mark.skipif(not os.environ.get("SCP_PREFERENCES_TEST_PYTHON"), reason="Set SCP_PREFERENCES_TEST_PYTHON to a Python with real SpectroChemPy")
@pytest.mark.parametrize("configuration_path", ["absolute", "file", "environment"])
def test_real_python_configuration_matches_fresh_workspace_after_save(tmp_path, monkeypatch, configuration_path):
    root = tmp_path / "installation"
    folder = root / "config/spectrochempy"
    folder.mkdir(parents=True)
    (root / core.MARKER).write_text(json.dumps({"kind": core.KIND, "id": "a" * 32, "root": str(root), "status": "ready"}))
    monkeypatch.setattr(prefs, "python_path", lambda root: Path(os.environ["SCP_PREFERENCES_TEST_PYTHON"]))
    first = root / "configured data" if configuration_path == "absolute" else folder / "data"
    first.mkdir()
    second = root / "new données"
    second.mkdir()
    python_config = folder / "GeneralPreferences.py"
    directory = {"absolute": repr(str(first)), "file": "str(Path(__file__).parent / 'data')", "environment": "str(Path(os.environ['SCP_CONFIG_HOME']) / 'data')"}[configuration_path]
    python_config.write_text("from pathlib import Path\nimport os\nc = get_config()\nc.GeneralPreferences.datadir = " + directory + "\nc.GeneralPreferences.csv_delimiter = ';'\n", encoding="utf-8")
    original = python_config.read_bytes()
    other_config = folder / "OtherPreferences.json"
    other_config.write_text('{"GeneralPreferences": {"use_qt": false}}')
    other_original = other_config.read_bytes()
    # Reuse the workspace font cache just as Desktop does on subsequent probes.
    cache = root / "config/matplotlib"
    cache.mkdir()
    if os.environ.get("MPLCONFIGDIR"):
        for index in Path(os.environ["MPLCONFIGDIR"]).glob("fontlist-v*.json"):
            (cache / index.name).write_bytes(index.read_bytes())
    actual = prefs._probe(root, folder)
    displayed = prefs.read_preferences(root)
    expected = {"datadir": str(first), "csv_delimiter": ";"}
    if "traceback_mode" in actual:
        expected["traceback_mode"] = "auto"
    assert {key: displayed[key] for key in actual} == actual == expected
    assert not (folder / prefs.FILENAME).exists()
    selected = {"datadir": str(second if configuration_path == "absolute" else first), "csv_delimiter": ","}
    prefs.save_preferences(root, selected, displayed["revision"])
    assert prefs._probe(root, folder) == {**expected, **selected}
    assert python_config.read_bytes() == original
    assert other_config.read_bytes() == other_original
    displayed = prefs.read_preferences(root)
    python_config.write_bytes(original + b"\n# independent edit\n")
    with pytest.raises(ValueError, match="since this window"):
        prefs.save_preferences(root, selected, displayed["revision"])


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


def test_probe_reuses_only_font_index_in_disposable_config(tmp_path, monkeypatch):
    from types import SimpleNamespace

    cache = tmp_path / "config/matplotlib"
    cache.mkdir(parents=True)
    index = cache / "fontlist-v3.11.0.json"
    index.write_text("index")
    (cache / "matplotlibrc").write_text("do not copy")
    stage = tmp_path / "stage"
    stage.mkdir()

    def run(command, **kwargs):
        folder = Path(kwargs["env"]["MPLCONFIGDIR"])
        assert folder == stage / "matplotlib"
        assert [p.name for p in folder.iterdir()] == [index.name]
        assert (folder / index.name).read_text() == "index"
        (folder / index.name).write_text("private")
        return SimpleNamespace(returncode=0, stdout=prefs.PREFIX + json.dumps(
            {"datadir": str(tmp_path), "csv_delimiter": ","}), stderr="")

    monkeypatch.setattr(prefs.subprocess, "run", run)
    prefs._probe(tmp_path, stage)
    assert index.read_text() == "index"


def test_error_modes_preserve_missing_field_and_reject_unknown_modes(tmp_path):
    base = {"datadir": str(tmp_path), "csv_delimiter": ","}
    current = dict(base, traceback_mode="full")
    assert prefs.validate_values(base, current) == current
    for mode in ("auto", "compact", "full"):
        selected = dict(base, traceback_mode=mode)
        assert prefs.validate_values(selected, current) == selected
    with pytest.raises(ValueError, match="Automatic"):
        prefs.validate_values(dict(base, traceback_mode="silent"), current)
    with pytest.raises(ValueError, match="does not support"):
        prefs.validate_values(current, base)


def test_dev_preferences_do_not_write_workspace_settings(workspace, tmp_path, monkeypatch):
    root, path = workspace
    original = path.read_bytes()
    dev = tmp_path / "Dev preferences"
    monkeypatch.setenv("SCPY_PREFERENCE_HOME", str(dev))
    result = prefs.read_preferences(root)
    prefs.save_preferences(root, {"datadir": result["datadir"], "csv_delimiter": ";"}, result["revision"])
    assert prefs.read_preferences(root)["csv_delimiter"] == ";"
    assert path.read_bytes() == original
