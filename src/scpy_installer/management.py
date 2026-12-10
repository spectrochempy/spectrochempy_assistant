"""Read live extension metadata and manage one installed component at a time."""

import json
import os
import re
import shutil
from pathlib import Path

from scpy_installer.connectors import AGENTS
from scpy_installer.connectors import STATE_KIND
from scpy_installer.connectors import _connection_guide
from scpy_installer.core import MARKER
from scpy_installer.core import CommandRunner
from scpy_installer.core import clean_environment
from scpy_installer.core import read_installation
from scpy_installer.core import uv_binary
from scpy_installer.launcher import python_path
from scpy_installer.plugins import external_plugin
from scpy_installer.windows_agents import install_windows_commands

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


def connector_state(root):
    directory = root / "connectors"
    if directory.is_symlink():
        raise ValueError("The connectors folder must not be a symbolic link")
    path = directory / "state.json"
    if not path.exists():
        if directory.exists():
            raise ValueError("The connectors folder is not managed by this installer")
        return {"kind": STATE_KIND, "agents": [], "status": "ready"}
    state = json.loads(path.read_text(encoding="utf-8"))
    if state.get("kind") != STATE_KIND:
        raise ValueError("Unrecognized connectors installation")
    for folder in ("npm", "node", "mistral-env", "bin"):
        if not (directory / folder).resolve().is_relative_to(directory.resolve()):
            raise ValueError("Private connector paths must stay inside the connectors folder")
    return state


def _npm_name(spec):
    return spec.rsplit("@", 1)[0]


def _connector_inventory(root):
    state = connector_state(root)
    result = []
    for name in state["agents"]:
        if name not in AGENTS:
            continue
        info = AGENTS[name]
        versions = []
        if "npm" in info:
            for spec in info["npm"]:
                package = _npm_name(spec)
                path = root / "connectors" / "npm" / "node_modules" / package / "package.json"
                version = json.loads(path.read_text())["version"] if path.is_file() else "missing"
                versions.append(f"{package}: {version}")
        else:
            env = root / "connectors" / "mistral-env"
            metadata = list(env.glob("**/mistral_vibe-*.dist-info/METADATA")) if env.exists() else []
            version = next((line[9:] for line in metadata[0].read_text().splitlines() if line.startswith("Version: ")), "missing") if metadata else "missing"
            versions.append(f"mistral-vibe: {version}")
        result.append({"id": name, "name": info["label"], "version": " | ".join(versions), "source": "Private workspace", "dependents": []})
    return result


def inspect_extensions(root, *, emit=print):
    root, manifest = read_installation(root)
    if manifest.get("status") != "ready":
        raise ValueError("Choose a ready workspace")
    runner = CommandRunner(root, emit=emit)
    data = json.loads(runner.run_command([python_path(root), "-c", INVENTORY_SCRIPT], _environment(root), capture=True))
    data["connectors"] = _connector_inventory(root)
    return data


def manage_extension(root, kind, component, action, *, source=None, uv=None, emit=print):
    if kind not in {"plugins", "connectors"} or action not in {"update", "uninstall"}:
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
            if kind == "plugins":
                _manage_plugin(root, item, action, source, executable, runner, env, data)
            else:
                _manage_connector(root, component, action, executable, runner, env)
            updated = inspect_extensions(root, emit=emit)
            if kind == "plugins":
                if action == "update" and not any(entry["id"] == component for entry in updated["plugins"]):
                    raise RuntimeError("The updated package no longer declares a SpectroChemPy plugin")
                manifest.get("scientific_channels", {}).pop(normalize(component), None)
                manifest["scientific_plugins"] = [{"package": entry["id"], **entry} for entry in updated["plugins"]]
                versions = runner.run_command([executable, "--no-config", "--quiet", "pip", "freeze", "--python", python_path(root)], env, capture=True)
                (root / "requirements-installed.txt").write_text(versions, encoding="utf-8")
            else:
                manifest["connectors"] = [entry["id"] for entry in updated["connectors"]]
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


def _manage_connector(root, name, action, uv, runner, env):
    state = connector_state(root)
    directory = root / "connectors"
    info = AGENTS[name]
    if "npm" in info:
        node = directory / "node" / ("node.exe" if os.name == "nt" else "bin/node")
        npm = directory / "node" / ("node_modules/npm/bin/npm-cli.js" if os.name == "nt" else "lib/node_modules/npm/bin/npm-cli.js")
        env = dict(env)
        env["PATH"] = str(node.parent) + os.pathsep + env.get("PATH", "")
        env["npm_config_cache"] = str(root / "cache" / "npm")
        packages = [_npm_name(spec) for spec in info["npm"]]
        command = [node, npm, "install" if action == "update" else "uninstall", "--prefix", directory / "npm", "--no-audit", "--no-fund"]
        if action == "update":
            command.extend(["--save-exact", *[package + ("@^1" if name == "opencode" else "@latest") for package in packages]])
        else:
            command.extend(packages)
        runner.run_command(command, env)
    else:
        vibe = directory / "mistral-env"
        if action == "uninstall":
            if vibe.exists():
                shutil.rmtree(vibe)
        else:
            python = vibe / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            if not python.is_file():
                raise ValueError("The Mistral environment is missing; reinstall the connector")
            runner.run_command([uv, "--no-config", "pip", "install", "--python", python, "--upgrade", "mistral-vibe"], env)
            runner.run_command([uv, "--no-config", "pip", "check", "--python", python], env)
    if action == "uninstall":
        state["agents"] = [agent for agent in state["agents"] if agent != name]
        if name == "opencode":
            for path in (directory / "bin" / "opencode", directory / "bin" / "opencode.cmd", directory / "opencode_bridge.py"):
                path.unlink(missing_ok=True)
    install_windows_commands(root, [spec for agent in state["agents"] for spec in AGENTS[agent].get("npm", [])], uv, runner.run_command, env)
    state["status"] = "ready"
    state["versions"] = {key: value for key, value in state.get("versions", {}).items() if key in state["agents"]}
    (directory / "state.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    _connection_guide(root, state["agents"])
