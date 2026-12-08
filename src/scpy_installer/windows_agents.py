"""Install native console entry points for private npm agents on Windows."""

import base64
import hashlib
import json
import os
import re
import shutil
import uuid
import zipfile

from scpy_installer.launcher import python_path

NAME = "scpy_private_agent_launchers"
KIND = "spectrochempy-windows-agent-launchers-v1"


def command_map(root, npm_specs):
    modules = root / "connectors/npm/node_modules"
    commands = {}
    for spec in npm_specs:
        package = modules / spec.rsplit("@", 1)[0]
        metadata = json.loads((package / "package.json").read_text(encoding="utf-8"))
        bins = metadata.get("bin", {})
        if isinstance(bins, str):
            bins = {metadata["name"].rsplit("/", 1)[-1]: bins}
        for name, source in bins.items():
            if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
                raise ValueError("Unsupported private agent command name")
            script = (package / source).resolve()
            if not script.is_relative_to(package.resolve()) or not script.is_file():
                raise ValueError(f"Invalid private agent entry point: {name}")
            if name in commands:
                raise ValueError(f"Duplicate private agent command: {name}")
            if name == "opencode":
                commands[name] = ["env/Scripts/python.exe", "connectors/opencode_bridge.py"]
            else:
                commands[name] = ["connectors/node/node.exe", script.relative_to(root.resolve()).as_posix()]
    return commands


def make_wheel(directory, commands):
    source = '''import json,subprocess,sys
from pathlib import Path

def _run(name):
    root = Path(sys.executable).absolute().parents[2]
    settings = json.loads((root / "connectors/windows-launchers.json").read_text(encoding="utf-8"))
    command = [str(root / part) for part in settings["commands"][name]]
    return subprocess.run([*command, *sys.argv[1:]], check=False).returncode
'''
    entries = []
    for name in sorted(commands):
        entry = "entry_" + hashlib.sha256(name.encode()).hexdigest()
        source += f"\ndef {entry}():\n    return _run({name!r})\n"
        entries.append(f"{name} = {NAME}:{entry}")
    digest = hashlib.sha256((source + json.dumps(commands, sort_keys=True)).encode()).hexdigest()
    version = "0.1.0+" + digest[:12]
    info = f"{NAME}-{version}.dist-info"
    files = {
        NAME + ".py": source.encode(),
        info + "/METADATA": f"Metadata-Version: 2.1\nName: scpy-private-agent-launchers\nVersion: {version}\nRequires-Python: >=3.11\n".encode(),
        info + "/WHEEL": b"Wheel-Version: 1.0\nGenerator: SpectroChemPy Assistant\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        info + "/entry_points.txt": ("[console_scripts]\n" + "\n".join(entries) + "\n").encode(),
    }
    rows = []
    for name, value in files.items():
        checksum = base64.urlsafe_b64encode(hashlib.sha256(value).digest()).decode().rstrip("=")
        rows.append(f"{name},sha256={checksum},{len(value)}")
    files[info + "/RECORD"] = ("\n".join([*rows, f"{info}/RECORD,,"]) + "\n").encode()
    directory.mkdir(parents=True, exist_ok=True)
    wheel = directory / f"{NAME}-{version}-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, value in files.items():
            archive.writestr(name, value)
    return wheel


def install_windows_commands(root, npm_specs, uv, run, env, *, system=None):
    if (system or os.name) != "nt":
        return
    manifest = root / "connectors/windows-launchers.json"
    if manifest.is_symlink() or (root / "connectors/bin").is_symlink():
        raise ValueError("Windows launcher paths must not be symbolic links")
    previous = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {"kind": KIND, "commands": {}}
    if previous.get("kind") != KIND:
        raise ValueError("Unrecognized Windows launcher configuration")
    if not all(re.fullmatch(r"[A-Za-z0-9_-]+", name) for name in previous["commands"]):
        raise ValueError("Invalid managed launcher name")
    commands = command_map(root, npm_specs)
    if commands:
        wheel = make_wheel(root / "cache/windows-launchers", commands)
        run([uv, "--no-config", "pip", "install", "--no-deps", "--reinstall-package", NAME.replace("_", "-"),
             "--python", python_path(root), wheel], env)
        target = root / "connectors/bin"
        target.mkdir(exist_ok=True)
        for name in commands:
            staged = target / f".{name}-{uuid.uuid4().hex}.exe"
            try:
                shutil.copy2(root / "env/Scripts" / (name + ".exe"), staged)
                staged.replace(target / (name + ".exe"))
            finally:
                staged.unlink(missing_ok=True)
    elif manifest.exists():
        run([uv, "--no-config", "pip", "uninstall", "--python", python_path(root), NAME.replace("_", "-")], env)
    for name in set(previous["commands"]) - set(commands):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            raise ValueError("Invalid managed launcher name")
        (root / "connectors/bin" / (name + ".exe")).unlink(missing_ok=True)
    if commands:
        manifest.write_text(json.dumps({"kind": KIND, "commands": commands}, indent=2) + "\n", encoding="utf-8")
    else:
        manifest.unlink(missing_ok=True)
