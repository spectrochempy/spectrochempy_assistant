"""Open the installed Electron application from the historical Python commands."""

import os
import shutil
import subprocess
import sys
from pathlib import Path


def desktop_command(*, system=None, environ=None, which=shutil.which, home=None):
    system = system or sys.platform
    environ = os.environ if environ is None else environ
    home = Path.home() if home is None else Path(home)
    selected = environ.get("SCPY_ASSISTANT_DESKTOP")
    if selected:
        candidate = Path(selected).expanduser().resolve()
        if system == "darwin" and candidate.suffix == ".app" and candidate.is_dir():
            return ["open", "-a", str(candidate)]
        if not candidate.is_file() or not os.access(candidate, os.X_OK):
            raise RuntimeError("SCPY_ASSISTANT_DESKTOP must name the installed Desktop executable or macOS .app.")
        if candidate == Path(sys.argv[0]).resolve():
            raise RuntimeError("Choose the Electron Desktop executable, not this Python compatibility command.")
        return [str(candidate)]
    executable = which("spectrochempy-assistant-desktop")
    if executable:
        return [executable]
    if system == "darwin":
        for folder in (home / "Applications", Path("/Applications")):
            bundle = folder / "SpectroChemPy Assistant.app"
            if bundle.is_dir():
                return ["open", "-a", str(bundle)]
    elif system == "win32":
        for base in (environ.get("LOCALAPPDATA"), environ.get("ProgramFiles")):
            if not base:
                continue
            parent = Path(base) / "Programs" if base == environ.get("LOCALAPPDATA") else Path(base)
            for folder in ("SpectroChemPy Assistant", "spectrochempy-assistant-desktop"):
                for name in ("spectrochempy-assistant-desktop.exe", "SpectroChemPy Assistant.exe"):
                    candidate = parent / folder / name
                    if candidate.is_file():
                        return [str(candidate)]
    else:
        candidate = Path("/opt/SpectroChemPy Assistant/spectrochempy-assistant-desktop")
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return [str(candidate)]
    raise RuntimeError(
        "Install SpectroChemPy Assistant Desktop (DMG, Windows installer or Linux deb), "
        "then open it from your applications menu. For a custom location, set "
        "SCPY_ASSISTANT_DESKTOP to its executable or macOS .app. "
        "The Python wheel provides the command-line tools and JupyterLab extension, not Electron."
    )


def launch_desktop():
    subprocess.Popen(desktop_command(), start_new_session=os.name != "nt")
    return 0
