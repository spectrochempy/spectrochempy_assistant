"""Private agent installations for Jupyter AI's existing ACP personas."""

import hashlib
import json
import os
import platform
import shutil
import ssl
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from scpy_installer.launcher import python_path
from scpy_installer.launcher import workspace_environment
from scpy_installer.windows_agents import install_windows_commands
from scpy_installer.windows_shell import batch_script
from scpy_installer.windows_shell import powershell_command

ASSETS = Path(__file__).parent / "assets"
CONNECTORS = json.loads((ASSETS / "connectors.json").read_text(encoding="utf-8"))
AGENTS = CONNECTORS["agents"]
STATE_KIND = "spectrochempy-private-connectors-v1"


def selected_agents(names):
    result = list(dict.fromkeys(names))
    unknown = set(result) - set(AGENTS)
    if unknown:
        raise ValueError(f"Unknown connectors: {', '.join(sorted(unknown))}")
    return result


def node_archive(version, system=None, machine=None):
    system = system or platform.system()
    machine = (machine or platform.machine()).lower()
    architecture = {"x86_64": "x64", "amd64": "x64", "arm64": "arm64", "aarch64": "arm64"}.get(machine)
    target = {"Linux": "linux", "Darwin": "darwin", "Windows": "win"}.get(system)
    if not architecture or not target:
        raise ValueError(f"Unsupported Node platform: {system} {machine}")
    suffix = ".zip" if system == "Windows" else ".tar.xz"
    return f"node-v{version}-{target}-{architecture}{suffix}"


def download(url, destination):
    if not url.startswith("https://nodejs.org/dist/"):
        raise ValueError("Node downloads must use the official HTTPS distribution endpoint")
    request = urllib.request.Request(url, headers={"User-Agent": "SpectroChemPy-Workspace-Setup/0.1"})  # noqa: S310
    with (
        urllib.request.urlopen(request, context=ssl.create_default_context(), timeout=120) as response,  # noqa: S310
        destination.open("wb") as handle,
    ):
        shutil.copyfileobj(response, handle)


def install_node(directory, cache, emit):
    version = CONNECTORS["node"]
    target = directory / "node"
    executable = target / ("node.exe" if os.name == "nt" else "bin/node")
    if executable.is_file():
        return target
    archive_name = node_archive(version)
    cache.mkdir(parents=True, exist_ok=True)
    archive = cache / archive_name
    checksums = cache / f"node-{version}-SHASUMS256.txt"
    base = f"https://nodejs.org/dist/v{version}/"
    emit(f"Downloading private Node.js {version}...")
    download(base + "SHASUMS256.txt", checksums)
    expected = next(
        (line.split()[0] for line in checksums.read_text().splitlines() if line.split()[-1] == archive_name),
        None,
    )
    if not expected:
        raise RuntimeError("Node archive is missing from the official checksum list")
    if not archive.exists() or hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
        download(base + archive_name, archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
        raise RuntimeError("Node archive checksum mismatch")
    with tempfile.TemporaryDirectory(prefix="node-extract-", dir=cache) as temporary:
        work = Path(temporary)
        if archive_name.endswith(".zip"):
            with zipfile.ZipFile(archive) as handle:
                for name in handle.namelist():
                    if not (work / name).resolve().is_relative_to(work.resolve()):
                        raise ValueError("Invalid Node archive member")
                handle.extractall(work)  # noqa: S202 — members are checked above
        else:
            with tarfile.open(archive) as handle:
                handle.extractall(work, filter="data")  # noqa: S202 — safe data filter is explicit
        extracted = work / archive_name.removesuffix(".zip").removesuffix(".tar.xz")
        shutil.move(str(extracted), target)
    return target


def install_connectors(root, names, uv, run, env, emit):
    names = selected_agents(names)
    directory = root / "connectors"
    state_path = directory / "state.json"
    if directory.is_symlink():
        raise ValueError("The connectors folder must not be a symbolic link")
    if directory.exists():
        if not state_path.is_file():
            raise ValueError("The connectors folder is not managed by this installer")
        state = json.loads(state_path.read_text(encoding="utf-8"))
        if state.get("kind") != STATE_KIND:
            raise ValueError("Unrecognized connectors installation")
    else:
        directory.mkdir(mode=0o700)
        state = {"kind": STATE_KIND, "agents": [], "status": "installing"}
    requested = [name for name in names if name not in state["agents"] or state.get("status") != "ready"]
    names = selected_agents([*state["agents"], *names])
    state["status"] = "installing"
    state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    try:
        npm_packages = [spec for name in requested for spec in AGENTS[name].get("npm", [])]
        if npm_packages:
            node_root = install_node(directory, root / "cache" / "connectors", emit)
            node = node_root / ("node.exe" if os.name == "nt" else "bin/node")
            npm = node_root / ("node_modules/npm/bin/npm-cli.js" if os.name == "nt" else "lib/node_modules/npm/bin/npm-cli.js")
            npm_env = dict(env)
            npm_env["PATH"] = str(node.parent) + os.pathsep + env.get("PATH", "")
            npm_env["npm_config_cache"] = str(root / "cache" / "npm")
            emit("Installing selected Node agents and ACP adapters...")
            run([node, npm, "install", "--prefix", directory / "npm", "--no-audit", "--no-fund", "--save-exact", *npm_packages], npm_env)
        if "mistral" in requested:
            vibe = directory / "mistral-env"
            if not vibe.exists():
                run([uv, "--no-config", "venv", "--python", python_path(root), vibe], env)
            vibe_python = vibe / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            emit("Installing Mistral Vibe in a separate Python environment...")
            run([uv, "--no-config", "pip", "install", "--python", vibe_python, AGENTS["mistral"]["python"]], env)
        if "opencode" in requested:
            _opencode_wrapper(root)
        install_windows_commands(root, [spec for name in names for spec in AGENTS[name].get("npm", [])], uv, run, env)
        state.update({"agents": names, "status": "ready", "versions": {name: AGENTS[name] for name in names}})
        state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        runtime = workspace_environment(root, base=env)
        for name in names:
            if not shutil.which(AGENTS[name]["command"], path=runtime["PATH"]):
                raise RuntimeError(f"Connector executable not found: {AGENTS[name]['command']}")
        _connection_guide(root, names)
    except Exception:
        state["status"] = "failed"
        state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        raise
    return names


def _opencode_wrapper(root):
    import shlex

    directory = root / "connectors"
    (directory / "bin").mkdir(exist_ok=True)
    config = root / "config" / "opencode"
    config.mkdir(parents=True, exist_ok=True)
    settings = config / "opencode.json"
    if not settings.exists():
        settings.write_text(
            json.dumps({"$schema": "https://opencode.ai/config.json", "permission": {"edit": "ask", "bash": "ask"}}, indent=2) + "\n"
        )
    bridge = directory / "opencode_bridge.py"
    bridge.write_text(
        "import os, subprocess, sys\nfrom pathlib import Path\n"
        "root = Path(__file__).resolve().parents[1]\n"
        "env = dict(os.environ)\n"
        "for key, part in [('XDG_CONFIG_HOME', 'config'), ('XDG_DATA_HOME', 'data'), ('XDG_CACHE_HOME', 'cache'), ('XDG_STATE_HOME', 'state')]:\n"
        "    env[key] = str(root / 'config' / 'opencode' / part)\n"
        "env['OPENCODE_CONFIG'] = str(root / 'config' / 'opencode' / 'opencode.json')\n"
        "program = root / 'connectors' / 'npm' / 'node_modules' / 'opencode-ai' / 'bin' / 'opencode.exe'\n"
        "raise SystemExit(subprocess.run([str(program), *sys.argv[1:]], env=env).returncode)\n",
        encoding="utf-8",
    )
    command = [str(python_path(root)), str(bridge)]
    if os.name == "nt":
        (directory / "bin" / "opencode.cmd").write_text(
            batch_script(command, forward_arguments=True), encoding="utf-8", newline=""
        )
    else:
        script = directory / "bin" / "opencode"
        script.write_text("#!/bin/sh\nexec " + shlex.join(command) + ' "$@"\n', encoding="utf-8")
        script.chmod(0o755)


def _connection_guide(root, names):
    import shlex

    lines = ["# Connect your AI agents", "", "Open a JupyterLab terminal (File > New > Terminal), using PowerShell on Windows.", "These commands explicitly use the workspace agents, even if other versions are installed on your computer.", ""]
    if not names:
        lines.extend([
            "No optional AI agent connector is installed yet.",
            "Reopen the installer and choose Install AI connectors... to select agents.",
            "If Jupyternaut is available, choose its provider in the Jupyter Chat settings.", "",
        ])
    for name in names:
        entry = AGENTS[name]
        command = [str(python_path(root)), str(root / "start.py"), "--agent-login", name]
        rendered = powershell_command(command) if os.name == "nt" else shlex.join(command)
        language = "powershell" if os.name == "nt" else "sh"
        lines.extend([f"## {entry['label']}", "", f"```{language}\n{rendered}\n```", ""])
    lines.extend([
        "Codex can use your ChatGPT account. Claude supports its own account or API configuration.",
        "Mistral Vibe and OpenCode have their own provider and account setup.",
        "No account, key or subscription is supplied or copied by the installer.",
        "After signing in, restart JupyterLab and select the agent in Jupyter Chat.",
        "You can converse and request notebooks in your preferred language.",
    ])
    (root / "workspace" / "AI-CONNECTIONS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
