"""Install optional plugins into an existing scientific environment."""

import json
import re
import tomllib
import zipfile
from email.parser import Parser
from pathlib import Path

from scpy_installer.core import ASSETS
from scpy_installer.core import MARKER
from scpy_installer.core import CommandRunner
from scpy_installer.core import clean_environment
from scpy_installer.core import read_installation
from scpy_installer.core import uv_binary
from scpy_installer.launcher import python_path
from scpy_installer.launcher import workspace_environment

OFFICIAL = json.loads((ASSETS / "plugins.json").read_text(encoding="utf-8"))


def external_plugin(value):
    value = str(value).strip()
    if not value or any(char in value for char in ("\n", "\r", "\x00")) or value.startswith("-"):
        raise ValueError("Enter a PyPI package name, a wheel, or a local plugin folder")
    path = Path(value).expanduser()
    if path.exists():
        path = path.resolve()
        if path.is_dir() and (path / "pyproject.toml").is_file():
            info = tomllib.loads((path / "pyproject.toml").read_text(encoding="utf-8"))
            project = info.get("project", {})
            if not project.get("entry-points", {}).get("spectrochempy.plugins"):
                raise ValueError("This project does not declare a spectrochempy.plugins entry point")
            name = project.get("name")
        elif path.is_file() and path.suffix == ".whl":
            with zipfile.ZipFile(path) as wheel:
                metadata = [item for item in wheel.namelist() if item.endswith(".dist-info/METADATA")]
                if len(metadata) != 1:
                    raise ValueError("Invalid wheel metadata")
                name = Parser().parsestr(wheel.read(metadata[0]).decode("utf-8"))["Name"]
                entries = metadata[0].removesuffix("METADATA") + "entry_points.txt"
                if entries not in wheel.namelist() or "[spectrochempy.plugins]" not in wheel.read(entries).decode("utf-8"):
                    raise ValueError("This wheel does not declare a spectrochempy.plugins entry point")
        else:
            raise ValueError("Choose a .whl file or a plugin folder containing pyproject.toml")
        if not name:
            raise ValueError("The plugin must declare its Python distribution name")
        return str(path), name
    match = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9._-]*)(?:==[A-Za-z0-9][A-Za-z0-9.+!-]*)?", value)
    if not match:
        raise ValueError("Use a PyPI name (optionally ==version) or an existing local wheel/folder")
    return value, match[1]


def plugin_requests(official, external=()):
    unknown = set(official) - set(OFFICIAL)
    if unknown:
        raise ValueError(f"Unknown official plugins: {', '.join(sorted(unknown))}")
    requests = [(f"{OFFICIAL[name]['package']}=={OFFICIAL[name]['version']}", OFFICIAL[name]["package"]) for name in dict.fromkeys(official)]
    requests.extend(external_plugin(value) for value in external)
    if not requests:
        raise ValueError("Select an official plugin or specify an external plugin")
    return requests


def install_plugins(root, official=(), external=(), *, uv=None, emit=print):
    root, manifest = read_installation(root)
    if manifest.get("status") != "ready":
        raise ValueError("Install the workspace before adding scientific plugins")
    requests = plugin_requests(official, external)
    lock = root / ".connectors-install.lock"
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError("Another workspace extension installation is already running") from None
    try:
        executable = Path(uv) if uv else uv_binary()
        env = clean_environment()
        env.update({"UV_PYTHON_INSTALL_DIR": str(root / "python"), "UV_CACHE_DIR": str(root / "cache")})
        with (root / "logs" / "plugins.log").open("a", encoding="utf-8") as log:
            runner = CommandRunner(root, emit=emit, log=log)
            inventory = runner.run_command([executable, "--no-config", "--quiet", "pip", "list", "--format", "json", "--python", python_path(root)], env, capture=True)
            freeze = "".join(f"{item['name']}=={item['version']}\n" for item in json.loads(inventory))
            constraints = root / "checks" / "requirements-before-plugins.txt"
            constraints.write_text(freeze, encoding="utf-8")
            command = [executable, "--no-config", "pip", "install", "--python", python_path(root), "--constraint", constraints, *[spec for spec, _ in requests]]
            emit("Checking compatibility while keeping installed package versions...")
            runner.run_command([*command, "--dry-run"], env)
            runner.run_command(command, env)
            runner.run_command([executable, "--no-config", "pip", "check", "--python", python_path(root)], env)
            check = root / "checks" / "inspect_plugins.py"
            check.write_text(
                "import json, re\nfrom importlib import metadata\nfrom pathlib import Path\n"
                "import spectrochempy as scp\n"
                "root = Path(__file__).resolve().parents[1]\n"
                "normalize = lambda text: re.sub(r'[-_.]+', '-', text).lower()\n"
                f"expected = {dict(requests)!r}\n"
                "entries = [{'name': ep.name, 'package': ep.dist.name, 'version': ep.dist.version, 'entry_point': ep.value} for ep in metadata.entry_points(group='spectrochempy.plugins')]\n"
                "found = {normalize(ep['package']) for ep in entries}\n"
                "missing = [name for name in expected.values() if normalize(name) not in found]\n"
                "result = {'spectrochempy': scp.__version__, 'entries': entries, 'missing': missing}\n"
                "(root / 'checks' / 'plugins.json').write_text(json.dumps(result, indent=2) + '\\n')\n"
                "print(scp.plugins(verbose=True))\n"
                "if missing: raise RuntimeError('No SpectroChemPy entry point found for: ' + ', '.join(missing))\n"
                f"for name in {list(official)!r}: getattr(scp, name)\n",
                encoding="utf-8",
            )
            runner.run_command([python_path(root), check], workspace_environment(root, base=env))
            installed = json.loads((root / "checks" / "plugins.json").read_text())
            for _, package in requests:
                manifest.get("scientific_channels", {}).pop(re.sub(r"[-_.]+", "-", package).lower(), None)
            manifest["scientific_plugins"] = installed["entries"]
            (root / MARKER).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            versions = runner.run_command([executable, "--no-config", "--quiet", "pip", "freeze", "--python", python_path(root)], env, capture=True)
            (root / "requirements-installed.txt").write_text(versions, encoding="utf-8")
        emit("Scientific plugins installed and discovered. Restart JupyterLab and its kernels.")
    finally:
        lock.rmdir()
    return root
