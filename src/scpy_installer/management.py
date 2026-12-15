"""Read live extension metadata and manage one installed component at a time."""

import json
import re
from pathlib import Path

from scpy_installer.core import MARKER
from scpy_installer.core import CommandRunner
from scpy_installer.core import clean_environment
from scpy_installer.core import read_installation
from scpy_installer.core import uv_binary
from scpy_installer.launcher import python_path
from scpy_installer.plugins import external_plugin

PROTECTED = {"spectrochempy", "jupyterlab", "ipykernel", "nbformat", "nbclient", "jupyter-ai"}
INVENTORY_SCRIPT = '''import json
from importlib import metadata
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from urllib.parse import unquote, urlparse
plugins = {}
for ep in metadata.entry_points(group="spectrochempy.plugins"):
    dist = ep.dist
    key = canonicalize_name(dist.name)
    source = json.loads(dist.read_text("direct_url.json") or "{}")
    url = source.get("url", "")
    local = unquote(urlparse(url).path) if url.startswith("file:") else ""
    if __import__('os').name == 'nt' and local.startswith('/') and len(local) > 2 and local[2] == ':': local = local[1:]
    plugins[key] = {"id": dist.name, "name": ep.name, "version": dist.version,
        "source": "project" if source.get("dir_info") is not None else ("wheel" if local else ("direct" if source else "PyPI")),
        "path": local, "dependents": []}
for dist in metadata.distributions():
    for value in dist.requires or []:
        req = Requirement(value)
        if req.marker and not req.marker.evaluate(): continue
        key = canonicalize_name(req.name)
        if key in plugins and canonicalize_name(dist.name) != key:
            plugins[key]["dependents"].append(dist.name)
print(json.dumps({"packages": [{"name": d.name, "version": d.version} for d in metadata.distributions()],
                  "plugins": list(plugins.values())}))
'''


def normalize(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def _environment(root):
    env = clean_environment()
    env.update({"UV_PYTHON_INSTALL_DIR": str(root / "python"), "UV_CACHE_DIR": str(root / "cache")})
    return env


def inspect_extensions(root, *, emit=print, lock=None):
    from scpy_installer.recovery import release_lock, take_lock

    root = Path(root).expanduser().resolve()
    owns_lock = lock is None
    lock = take_lock(root) if owns_lock else lock
    primary = None
    try:
        root, manifest = read_installation(root)
        if manifest.get("status") != "ready":
            raise ValueError("Choose a ready workspace")
        runner = CommandRunner(root, emit=emit)
        return json.loads(runner.run_command([python_path(root), "-c", INVENTORY_SCRIPT], _environment(root), capture=True))
    except BaseException as exc:
        primary = exc
        raise
    finally:
        if owns_lock:
            release_lock(lock, primary)


def manage_extension(root, kind, component, action, *, source=None, uv=None, emit=print):
    if kind != "plugins" or action not in {"update", "uninstall"}:
        raise ValueError("Choose an extension and a supported action")
    root, manifest = read_installation(root)
    if manifest.get("status") != "ready":
        raise ValueError("Choose a ready workspace")
    from scpy_installer.recovery import (
        RECOVERY_REQUIRED,
        RecoveryRequired,
        _note,
        begin_recovery,
        create_snapshot,
        finish_recovery,
        managed_directory,
        open_operation_log,
        release_lock,
        replace_metadata,
        report_progress,
        restore_snapshot,
        take_lock,
    )
    from scpy_installer.restart import running_servers, wait_for_workspace_python

    lock = take_lock(root)
    primary = None
    snapshot = None
    mutated = False

    def before_mutation():
        nonlocal snapshot, mutated
        if running_servers(root):
            raise ValueError("Close JupyterLab before changing software")
        snapshot = create_snapshot(root, f"Before changing {component}", emit=emit, lock=lock)
        wait_for_workspace_python(root)
        begin_recovery(lock, snapshot, "extension change")
        mutated = True

    try:
        _, manifest = read_installation(root)
        data = inspect_extensions(root, emit=emit, lock=lock)
        item = next((item for item in data[kind] if item["id"] == component), None)
        if item is None:
            raise ValueError("This extension is no longer installed. Refresh the list.")
        executable = Path(uv) if uv else uv_binary()
        env = _environment(root)
        checks = managed_directory(root, "checks")
        with open_operation_log(root, "extensions.log") as log:
            runner = CommandRunner(root, emit=emit, log=log)
            _manage_plugin(root, item, action, source, executable, runner, env, data, before_mutation)
            updated = inspect_extensions(root, emit=emit, lock=lock)
            if action == "update" and not any(entry["id"] == component for entry in updated["plugins"]):
                raise RuntimeError("The updated package no longer declares a SpectroChemPy plugin")
            manifest.get("scientific_channels", {}).pop(normalize(component), None)
            manifest["scientific_plugins"] = [{"package": entry["id"], **entry} for entry in updated["plugins"]]
            versions = runner.run_command([executable, "--no-config", "--quiet", "pip", "freeze", "--python", python_path(root)], env, capture=True)
            replace_metadata(root / "requirements-installed.txt", versions.encode())
            replace_metadata(root / MARKER, (json.dumps(manifest, indent=2) + "\n").encode())
            replace_metadata(checks / "extensions.json", (json.dumps(updated, indent=2) + "\n").encode())
        finish_recovery(lock)
        report_progress(emit, "Extension operation finished. Restart JupyterLab and its kernels.")
        return updated
    except BaseException as exc:
        primary = exc
        if mutated:
            try:
                restore_snapshot(root, snapshot, emit=emit, lock=lock, uv=executable)
            except BaseException as rollback:  # noqa: BLE001 - keep the journal on interruption
                primary = RecoveryRequired(RECOVERY_REQUIRED)
                _note(primary, rollback)
                raise primary from exc
        raise
    finally:
        release_lock(lock, primary)


def _manage_plugin(root, item, action, source, uv, runner, env, inventory, before_mutation):
    from scpy_installer.recovery import managed_directory, replace_metadata

    name = item["id"]
    if normalize(name) in PROTECTED:
        raise ValueError("Core workspace packages cannot be managed as plugins")
    if action == "uninstall":
        if item["dependents"]:
            raise ValueError(f"Cannot remove {name}; required by: {', '.join(sorted(set(item['dependents'])))}")
        before_mutation()
        runner.run_command([uv, "--no-config", "pip", "uninstall", "--python", python_path(root), name], env)
    else:
        spec = name
        if source or item["source"] in {"project", "wheel", "direct"}:
            if not source and item["source"] != "project":
                raise ValueError("Choose the replacement wheel or project for this externally installed plugin")
            spec, distribution = external_plugin(source or item["path"])
            if normalize(distribution) != normalize(name):
                raise ValueError("The replacement must have the same distribution name as the selected plugin")
        constraints = managed_directory(root, "checks") / "requirements-before-update.txt"
        replace_metadata(constraints, "".join(
            f"{entry['name']}=={entry['version']}\n" for entry in inventory["packages"]
            if normalize(entry["name"]) != normalize(name)
        ).encode())
        command = [uv, "--no-config", "pip", "install", "--python", python_path(root), "--constraint", constraints, "--upgrade-package", name]
        if item["source"] != "PyPI" or source:
            command.extend(["--reinstall-package", name])
        command.append(spec)
        runner.run_command([*command, "--dry-run"], env)
        before_mutation()
        runner.run_command(command, env)
    runner.run_command([uv, "--no-config", "pip", "check", "--python", python_path(root)], env)
