"""Collect notices from the same distributions used by the native build."""

import shutil
import sys
import sysconfig
from importlib.metadata import distribution
from pathlib import Path


def python_license():
    for directory in (Path(sysconfig.get_path("stdlib")), Path(sys.base_prefix)):
        for name in ("LICENSE.txt", "LICENSE"):
            candidate = directory / name
            if candidate.is_file():
                return candidate
    raise FileNotFoundError("The controller build needs the CPython license.")


def collect_licenses(root, upstream, target):
    target.mkdir()
    electron = upstream / "node_modules/electron/dist"
    files = {
        "LICENSE": root / "LICENSE",
        "THIRD_PARTY_NOTICES.md": root / "THIRD_PARTY_NOTICES.md",
        "JupyterLab-Desktop.txt": upstream / "LICENSE",
        "Electron.txt": electron / "LICENSE",
        "LICENSES.chromium.html": electron / "LICENSES.chromium.html",
        "Python.txt": python_license(),
        "third-party-licenses.json": root / (
            "src/scpy_installer/assets/save_bridge/labextension/static/third-party-licenses.json"
        ),
    }
    for name, source in files.items():
        shutil.copyfile(source, target / name)

    for name in ("uv", "pyinstaller", "packaging", "certifi", "mcp"):
        package = distribution(name)
        folder = target / f"{name}-{package.version}"
        for item in package.files or ():
            if not item.parts[0].endswith(".dist-info"):
                continue
            if not item.name.upper().startswith(("LICENSE", "COPYING", "NOTICE")):
                continue
            destination = folder.joinpath(*item.parts[1:])
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(package.locate_file(item), destination)
        if not folder.exists():
            raise FileNotFoundError(f"Missing license for {name} {package.version}")
