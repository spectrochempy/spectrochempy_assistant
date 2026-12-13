"""Installed launcher, executed with the workspace's private Python."""

import argparse
import json
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
from pathlib import Path


def workspace_environment(root, base=None):
    env = dict(os.environ if base is None else base)
    for key in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "CONDA_PREFIX"):
        env.pop(key, None)
    paths = {
        "JUPYTER_CONFIG_DIR": root / "config" / "jupyter",
        "JUPYTER_DATA_DIR": root / "config" / "jupyter-data",
        "JUPYTER_RUNTIME_DIR": root / "config" / "runtime",
        "IPYTHONDIR": root / "config" / "ipython",
        "SCP_CONFIG_HOME": root / "config" / "spectrochempy",
        "MPLCONFIGDIR": root / "config" / "matplotlib",
    }
    for key, path in paths.items():
        path.mkdir(parents=True, exist_ok=True)
        env[key] = str(path)
    bin_path = root / "env" / ("Scripts" if os.name == "nt" else "bin")
    env["PATH"] = os.pathsep.join((str(bin_path), env.get("PATH", "")))
    env["JUPYTER_PATH"] = str(root / "env" / "share" / "jupyter")
    env["PYTHONNOUSERSITE"] = "1"
    env["PYTHONUTF8"] = "1"
    env["JUPYTER_PLATFORM_DIRS"] = "1"
    return env


def retire_managed_chat(root, configuration, env):
    """Overlay settings for legacy AI workspaces without changing user config."""
    marker = root / ".spectrochempy-workspace.json"
    if not marker.is_file() or json.loads(marker.read_text(encoding="utf-8")).get("ai") is not True:
        return
    server_modules = (
        "jupyter_ai", "jupyter_ai_acp_client", "jupyter_ai_chat_commands",
        "jupyter_ai_jupyternaut", "jupyter_ai_litellm", "jupyter_ai_persona_manager",
        "jupyter_ai_router", "jupyter_ai_tools", "jupyterlab_chat",
    )
    lab_packages = (
        "@jupyter-ai/acp-client", "@jupyter-ai/chat-commands", "@jupyter-ai/core",
        "@jupyter-ai/jupyternaut", "@jupyter-ai/persona-manager", "@jupyter-ai/router",
        "jupyter-ai", "jupyterlab-chat-extension",
    )
    page = configuration / "labconfig"
    page.mkdir()
    (page / "page_config.json").write_text(
        json.dumps({"disabledExtensions": dict.fromkeys(lab_packages, True)}), encoding="utf-8"
    )
    existing = root / "config" / "jupyter" / "jupyter_server_config.py"
    wrapper = configuration / "assistant_server_config.py"
    # Apply the retired extension overrides after the existing explicit config.
    wrapper.write_text(
        "import os\n"
        "from traitlets.config.loader import ConfigFileNotFound, JSONFileConfigLoader\n"
        f"load_subconfig({existing.name!r}, {str(existing.parent)!r})\n"
        "try:\n"
        f"    c.merge(JSONFileConfigLoader({existing.with_suffix('.json').name!r}, {str(existing.parent)!r}).load_config())\n"
        "except ConfigFileNotFound:\n"
        "    pass\n"
        f"c.ServerApp.jpserver_extensions.update({dict.fromkeys(server_modules, False)!r})\n"
        "os.environ['SCPY_MANAGED_CHAT_RETIRED'] = '1'\n",
        encoding="utf-8",
    )
    extra_config = env.get("JUPYTER_CONFIG_PATH")
    env["JUPYTER_CONFIG_PATH"] = os.pathsep.join(filter(None, (str(configuration), extra_config)))
    return wrapper



def python_path(root):
    if sys.platform == "win32":
        return root / "env" / "Scripts" / "python.exe"
    return root / "env" / "bin" / "python"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=8888)
    parser.add_argument("--desktop", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    env = workspace_environment(root)
    if args.check:
        command = [str(python_path(root)), str(root / "check.py")]
    else:
        welcome = "Welcome.ipynb" if (root / "workspace" / "Welcome.ipynb").exists() else "Bienvenue.ipynb"
        command = [
            str(python_path(root)), "-m", "jupyterlab",
            "--config", str(root / "config" / "jupyter" / "jupyter_server_config.py"),
            f"--ServerApp.root_dir={root / 'workspace'}",
            f"--ServerApp.default_url=/lab/tree/{welcome}",
            f"--ServerApp.port={args.port}",
        ]
        if args.no_browser:
            command.append("--no-browser")
        if args.desktop:
            command.append("--LabApp.expose_app_in_browser=True")
    env.pop("SCPY_MANAGED_CHAT_RETIRED", None)
    with TemporaryDirectory(prefix="assistant-jupyter-", dir=env["JUPYTER_RUNTIME_DIR"]) as configuration:
        if not args.check:
            override = retire_managed_chat(root, Path(configuration), env)
            if override is not None:
                command[command.index("--config") + 1] = str(override)
        result = subprocess.run(command, env=env, cwd=root / "workspace", check=False)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
