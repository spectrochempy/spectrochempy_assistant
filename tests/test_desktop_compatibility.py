import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from scpy_installer.desktop_launcher import desktop_command


@pytest.mark.skipif(os.name == "nt", reason="POSIX executable boundary; Windows needs a native executable trial")
@pytest.mark.parametrize("entry", ["spectrochempy-assistant", "spectrochempy-setup"])
def test_compatibility_entry_opens_real_process_without_tk(tmp_path, entry):
    folder = tmp_path / "Desktop with spaces and é"
    folder.mkdir()
    executable = folder / "desktop"
    executable.write_text(f'#!{sys.executable}\nimport os, json\nfrom pathlib import Path\nPath(os.environ["SCPY_LAUNCH_PROBE"]).write_text(json.dumps(__import__("sys").argv))\n')
    executable.chmod(0o700)
    blocker = tmp_path / "no-tk"
    blocker.mkdir()
    (blocker / "tkinter.py").write_text('raise RuntimeError("Tk must not be imported")\n')
    result_file = tmp_path / "launched.json"
    command = shutil.which(entry)
    assert command, "Test the installed console entrypoint"
    env = dict(os.environ, SCPY_ASSISTANT_DESKTOP=str(executable), SCPY_LAUNCH_PROBE=str(result_file),
               PYTHONPATH=os.pathsep.join([str(blocker), str(Path(__file__).parents[1] / "src")]))
    result = subprocess.run([command], input="", capture_output=True, text=True, env=env, timeout=15)
    assert result.returncode == 0, result.stderr
    deadline = time.monotonic() + 5
    while not result_file.exists() and time.monotonic() < deadline:
        time.sleep(0.02)
    assert json.loads(result_file.read_text()) == [str(executable)]


def test_windows_per_user_desktop_discovery(tmp_path):
    executable = tmp_path / "Programs/SpectroChemPy Assistant/spectrochempy-assistant-desktop.exe"
    executable.parent.mkdir(parents=True)
    executable.touch()
    assert desktop_command(system="win32", environ={"LOCALAPPDATA": str(tmp_path)}, which=lambda name: None) == [str(executable)]


def test_macos_bundle_uses_launch_services(tmp_path):
    bundle = tmp_path / "SpectroChemPy Assistant.app"
    bundle.mkdir()
    assert desktop_command(system="darwin", environ={"SCPY_ASSISTANT_DESKTOP": str(bundle)}, which=lambda name: None) == ["open", "-a", str(bundle)]


def test_invalid_explicit_location_does_not_launch_a_different_app(tmp_path):
    with pytest.raises(RuntimeError, match="SCPY_ASSISTANT_DESKTOP"):
        desktop_command(environ={"SCPY_ASSISTANT_DESKTOP": str(tmp_path / "missing")}, which=lambda name: pytest.fail("No silent fallback"))


def test_missing_desktop_explains_wheel_boundary():
    with pytest.raises(RuntimeError, match="Python wheel.*not Electron"):
        desktop_command(system="win32", environ={}, which=lambda name: None)
