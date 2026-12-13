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


def inspect_extensions(root, *, emit=print):
    root, manifest = read_installation(root)
    if manifest.get("status") != "ready":
        raise ValueError("Choose a ready workspace")
    runner = CommandRunner(root, emit=emit)
    data = json.loads(runner.run_command([python_path(root), "-c", INVENTORY_SCRIPT], _environment(root), capture=True))
    return data


def manage_extension(root, kind, component, action, *, source=None, uv=None, emit=print):
    if kind != "plugins" or action not in {"update", "uninstall"}:
        raise ValueError("Choose an extension and a supported action")
    root, manifest = read_installation(root)
    if manifest.get("status") != "ready":
        raise ValueError("Choose a ready workspace")
    lock = root / ".connectors-install.lock"
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError("Another workspace extension operation is already running") from None
    try:
        data = inspect_extensions(root, emit=emit)
        item = next((item for item in data[kind] if item["id"] == component), None)
        if item is None:
            raise ValueError("This extension is no longer installed. Refresh the list.")
        if action == "update":
            from scpy_installer.recovery import create_snapshot
            from scpy_installer.restart import running_servers

            if running_servers(root):
                raise ValueError("Close JupyterLab before updating software")
            create_snapshot(root, f"Before updating {component}", emit=emit)
        executable = Path(uv) if uv else uv_binary()
        env = _environment(root)
        with (root / "logs" / "extensions.log").open("a", encoding="utf-8") as log:
            runner = CommandRunner(root, emit=emit, log=log)
            _manage_plugin(root, item, action, source, executable, runner, env, data)
            updated = inspect_extensions(root, emit=emit)
            if action == "update" and not any(entry["id"] == component for entry in updated["plugins"]):
                raise RuntimeError("The updated package no longer declares a SpectroChemPy plugin")
            manifest.get("scientific_channels", {}).pop(normalize(component), None)
            manifest["scientific_plugins"] = [{"package": entry["id"], **entry} for entry in updated["plugins"]]
            versions = runner.run_command([executable, "--no-config", "--quiet", "pip", "freeze", "--python", python_path(root)], env, capture=True)
            (root / "requirements-installed.txt").write_text(versions, encoding="utf-8")
            (root / MARKER).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            (root / "checks" / "extensions.json").write_text(json.dumps(updated, indent=2) + "\n", encoding="utf-8")
        emit("Extension operation finished. Restart JupyterLab and its kernels.")
        return updated
    finally:
        lock.rmdir()


def _manage_plugin(root, item, action, source, uv, runner, env, inventory):
    name = item["id"]
    if normalize(name) in PROTECTED:
        raise ValueError("Core workspace packages cannot be managed as plugins")
    if action == "uninstall":
        if item["dependents"]:
            raise ValueError(f"Cannot remove {name}; required by: {', '.join(sorted(set(item['dependents'])))}")
        runner.run_command([uv, "--no-config", "pip", "uninstall", "--python", python_path(root), name], env)
    else:
        spec = name
        if source or item["source"] in {"project", "wheel", "direct"}:
            if not source and item["source"] != "project":
                raise ValueError("Choose the replacement wheel or project for this externally installed plugin")
            spec, distribution = external_plugin(source or item["path"])
            if normalize(distribution) != normalize(name):
                raise ValueError("The replacement must have the same distribution name as the selected plugin")
        constraints = root / "checks" / "requirements-before-update.txt"
        constraints.write_text("".join(f"{entry['name']}=={entry['version']}\n" for entry in inventory["packages"] if normalize(entry["name"]) != normalize(name)), encoding="utf-8")
        command = [uv, "--no-config", "pip", "install", "--python", python_path(root), "--constraint", constraints, "--upgrade-package", name]
        if item["source"] != "PyPI" or source:
            command.extend(["--reinstall-package", name])
        command.append(spec)
        runner.run_command([*command, "--dry-run"], env)
        runner.run_command(command, env)
    runner.run_command([uv, "--no-config", "pip", "check", "--python", python_path(root)], env)
