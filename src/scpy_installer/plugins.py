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
    try:
        _, manifest = read_installation(root)
        executable = Path(uv) if uv else uv_binary()
        env = clean_environment()
        env.update({"UV_PYTHON_INSTALL_DIR": str(root / "python"), "UV_CACHE_DIR": str(root / "cache")})
        checks = managed_directory(root, "checks")
        with open_operation_log(root, "plugins.log") as log:
            runner = CommandRunner(root, emit=emit, log=log)
            inventory = runner.run_command([executable, "--no-config", "--quiet", "pip", "list", "--format", "json", "--python", python_path(root)], env, capture=True)
            freeze = "".join(f"{item['name']}=={item['version']}\n" for item in json.loads(inventory))
            constraints = checks / "requirements-before-plugins.txt"
            replace_metadata(constraints, freeze.encode())
            command = [executable, "--no-config", "pip", "install", "--python", python_path(root), "--constraint", constraints, *[spec for spec, _ in requests]]
            emit("Checking compatibility while keeping installed package versions...")
            runner.run_command([*command, "--dry-run"], env)
            if running_servers(root):
                raise ValueError("Close JupyterLab before adding plugins")
            snapshot = create_snapshot(root, "Before adding plugins", emit=emit, lock=lock)
            wait_for_workspace_python(root)
            begin_recovery(lock, snapshot, "plugin installation")
            mutated = True
            runner.run_command(command, env)
            runner.run_command([executable, "--no-config", "pip", "check", "--python", python_path(root)], env)
            check = checks / "inspect_plugins.py"
            script = (
                "import json, re, os\nfrom importlib import metadata\nfrom pathlib import Path\n"
                "from tempfile import NamedTemporaryFile\n"
                "import spectrochempy as scp\n"
                "root = Path(__file__).resolve().parents[1]\n"
                "normalize = lambda text: re.sub(r'[-_.]+', '-', text).lower()\n"
                f"expected = {dict(requests)!r}\n"
                "entries = [{'name': ep.name, 'package': ep.dist.name, 'version': ep.dist.version, 'entry_point': ep.value} for ep in metadata.entry_points(group='spectrochempy.plugins')]\n"
                "found = {normalize(ep['package']) for ep in entries}\n"
                "missing = [name for name in expected.values() if normalize(name) not in found]\n"
                "result = {'spectrochempy': scp.__version__, 'entries': entries, 'missing': missing}\n"
                "temporary = None\n"
                "try:\n"
                "    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=root / 'checks', delete=False) as report:\n"
                "        temporary = Path(report.name)\n"
                "        json.dump(result, report, indent=2)\n"
                "    os.replace(temporary, root / 'checks' / 'plugins.json')\n"
                "finally:\n"
                "    if temporary is not None:\n"
                "        temporary.unlink(missing_ok=True)\n"
                "print(scp.plugins(verbose=True))\n"
                "if missing: raise RuntimeError('No SpectroChemPy entry point found for: ' + ', '.join(missing))\n"
                f"for name in {list(official)!r}: getattr(scp, name)\n"
            )
            replace_metadata(check, script.encode())
            runner.run_command([python_path(root), check], workspace_environment(root, base=env))
            installed = json.loads((root / "checks" / "plugins.json").read_text())
            for _, package in requests:
                manifest.get("scientific_channels", {}).pop(re.sub(r"[-_.]+", "-", package).lower(), None)
            manifest["scientific_plugins"] = installed["entries"]
            replace_metadata(root / MARKER, (json.dumps(manifest, indent=2) + "\n").encode())
            versions = runner.run_command([executable, "--no-config", "--quiet", "pip", "freeze", "--python", python_path(root)], env, capture=True)
            replace_metadata(root / "requirements-installed.txt", versions.encode())
        finish_recovery(lock)
        report_progress(emit, "Scientific plugins installed and discovered. Restart JupyterLab and its kernels.")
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
    return root
