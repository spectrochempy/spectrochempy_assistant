"""Read and validate public SCP preferences without touching the live config."""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

from scpy_installer.core import clean_environment, read_installation
from scpy_installer.launcher import python_path


DELIMITERS = {"Comma (,)": ",", "Semicolon (;)": ";", "Space": " "}
FILENAME = "GeneralPreferences.json"
PREFIX = "SCP_PREFERENCES:"
PROBE = '''import json, sys
sys.path[:0] = sys.argv[1:]
import spectrochempy as scp
values = json.load(sys.stdin)
for name, value in values.items():
    setattr(scp.preferences, name, value)
prefs = {
    "datadir": str(scp.preferences.datadir),
    "csv_delimiter": scp.preferences.csv_delimiter,
}
try:
    prefs["traceback_mode"] = scp.preferences.traceback_mode
except (AttributeError, KeyError):
    pass  # Older preferences proxies raise KeyError for unknown attributes.
print("SCP_PREFERENCES:" + json.dumps(prefs))
'''


def _config(root):
    for path in (root / "config", root / "config/spectrochempy", root / "env"):
        if path.is_symlink():
            raise ValueError("Preference and environment folders must stay inside the workspace")
    folder = Path(os.environ.get("SCPY_PREFERENCE_HOME", root / "config/spectrochempy"))
    if not folder.is_absolute() or folder.is_symlink():
        raise ValueError("Check the kernel preferences folder")
    path = folder / FILENAME
    if path.is_symlink():
        raise ValueError("The preference file must not be a symbolic link")
    return folder, path


def _snapshot(path):
    content = path.read_bytes() if path.exists() else None
    document = json.loads(content.decode("utf-8")) if content is not None else {}
    if not isinstance(document, dict) or not isinstance(document.get("GeneralPreferences", {}), dict):
        raise ValueError("Unrecognized SpectroChemPy preferences; the existing file was kept")
    return document


def _inputs(folder):
    inputs = {}
    for path in folder.iterdir() if folder.exists() else ():
        if path.suffix not in {".py", ".json"}:
            continue
        if path.is_symlink() or not path.is_file():
            raise ValueError("Preference inputs must be regular files inside the workspace")
        inputs[path.name] = path.read_bytes()
    return inputs


def _revision(inputs):
    digest = hashlib.sha256()
    for name, content in inputs.items():
        digest.update(name.encode("utf-8") + b"\0")
        digest.update(len(content).to_bytes(8, "big") + content)
    return digest.hexdigest()


@contextmanager
def _stage(root):
    root, manifest = read_installation(root)
    if manifest.get("status") != "ready":
        raise ValueError("Choose a ready workspace")
    folder, path = _config(root)
    from scpy_installer.recovery import release_lock, take_lock

    lock = take_lock(root)
    primary = None
    try:
        inputs = _inputs(folder)
        document = _snapshot(path)
        revision = _revision(inputs)
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".preferences-", dir=folder.parent) as temporary:
            stage = Path(temporary)
            for name, content in inputs.items():
                if name.endswith(".py"):
                    origin = str(folder / name)
                    (stage / name).write_text(
                        f"__file__ = {origin!r}\n"
                        "import os as _scpy_os\n"
                        "_scpy_staged_home = _scpy_os.environ['SCP_CONFIG_HOME']\n"
                        f"_scpy_os.environ['SCP_CONFIG_HOME'] = {str(folder)!r}\n"
                        "try:\n"
                        f"    exec(compile({content!r}, __file__, 'exec'))\n"
                        "finally:\n"
                        "    _scpy_os.environ['SCP_CONFIG_HOME'] = _scpy_staged_home\n",
                        encoding="utf-8",
                    )
                else:
                    (stage / name).write_bytes(content)
            yield root, path, stage, document, revision
    except BaseException as exc:
        primary = exc
        raise
    finally:
        release_lock(lock, primary)


def _probe(root, stage, values=None):
    env = clean_environment()
    # SCP setters persist immediately. Both reading and editing therefore run in
    # a disposable configuration, never the user's live configuration.
    for key, name in (("SCP_CONFIG_HOME", ""), ("MPLCONFIGDIR", "matplotlib"), ("SCP_LOGS", "logs")):
        folder = stage / name
        folder.mkdir(exist_ok=True)
        env[key] = str(folder)
    # A fresh Matplotlib font scan can take tens of seconds on macOS.
    # Seed only the disposable cache, never matplotlibrc or any live settings.
    cache = root / "config" / "matplotlib"
    target = stage / "matplotlib"
    if not cache.is_symlink() and cache != target:
        try:
            for source in cache.glob("fontlist-v*.json"):
                dest = target / source.name
                if not source.is_symlink() and source.is_file() and not dest.exists() and not dest.is_symlink():
                    shutil.copyfile(source, dest)
        except OSError:
            pass  # Matplotlib can build the index itself.
    env["DOC_BUILDING"] = "1"  # No unrelated background update check.
    sources = os.environ.get("SCPY_PREFERENCE_SOURCES")
    paths = sources.split(os.pathsep) if sources else []
    if paths and not (Path(paths[0]) / "spectrochempy/__init__.py").is_file():
        raise ValueError("Check the Dev kernel Core source folder")
    result = subprocess.run(
        [str(python_path(root)), "-I", "-X", "utf8", "-c", PROBE, *paths],
        input=json.dumps(values or {}), text=True, encoding="utf-8",
        capture_output=True, env=env, cwd=stage, timeout=60,
    )
    if result.returncode:
        raise ValueError("Could not read or validate SpectroChemPy preferences:\n" + result.stderr[-2500:])
    lines = [line[len(PREFIX):] for line in result.stdout.splitlines() if line.startswith(PREFIX)]
    if len(lines) != 1:
        raise ValueError("SpectroChemPy did not return its preferences")
    values = json.loads(lines[0])
    if not isinstance(values.get("datadir"), str) or not isinstance(values.get("csv_delimiter"), str):
        raise ValueError("SpectroChemPy returned unrecognized preferences")
    return values


def read_preferences(root):
    with _stage(root) as (root, path, stage, document, revision):
        return {**_probe(root, stage), "revision": revision}


def validate_values(values, current):
    if not isinstance(values, dict) or set(values) - {"traceback_mode"} != {"datadir", "csv_delimiter"}:
        raise ValueError("Choose a data folder and CSV separator")
    directory = values["datadir"]
    if not isinstance(directory, str) or not directory.strip():
        raise ValueError("Choose an existing data folder")
    directory = Path(directory).expanduser()
    if not directory.is_absolute():
        raise ValueError("Use an absolute path for the data folder")
    if str(directory) != current["datadir"]:
        if not directory.is_dir() or not os.access(directory, os.R_OK | os.X_OK):
            raise ValueError("The data folder must exist and be readable")
    delimiter = values["csv_delimiter"]
    # Preserve a legacy value on an unrelated folder edit, but offer only the
    # separators supported by both the public preference and CSV writer.
    if delimiter not in DELIMITERS.values() and delimiter != current["csv_delimiter"]:
        raise ValueError("Choose Comma, Semicolon or Space as the CSV separator")
    selected = {"datadir": str(directory), "csv_delimiter": delimiter}
    if "traceback_mode" in current:
        mode = values.get("traceback_mode", current["traceback_mode"])
        if mode not in ("auto", "compact", "full"):
            raise ValueError("Choose Automatic, Compact or Full for SpectroChemPy errors")
        selected["traceback_mode"] = mode
    elif "traceback_mode" in values:
        raise ValueError("This SpectroChemPy version does not support error display settings")
    return selected


def save_preferences(root, values, revision):
    with _stage(root) as (root, path, stage, document, original_revision):
        if revision != original_revision:
            raise ValueError("Preferences changed since this window opened. Cancel and reopen it to load the latest values.")
        current = _probe(root, stage)
        selected = validate_values(values, current)
        changes = {key: value for key, value in selected.items() if current[key] != value}
        if not changes:
            return {**current, "revision": revision}
        _probe(root, stage, changes)
        # Persistence failures can be warnings in SCP. A fresh process must read
        # the values back successfully before anything is published.
        if _probe(root, stage) != selected:
            raise ValueError("SpectroChemPy could not persist these preferences. No changes were saved.")
        document.setdefault("GeneralPreferences", {}).update(changes)
        _config(root)
        if _revision(_inputs(path.parent)) != original_revision:
            raise ValueError("Preferences changed while saving. No changes were applied; reopen this window.")
        pending = stage / "validated.json"
        pending.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        pending.chmod(0o600)
        os.replace(pending, path)
        return {**selected, "revision": _revision(_inputs(path.parent))}
