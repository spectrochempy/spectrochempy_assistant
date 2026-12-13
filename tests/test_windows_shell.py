"""Exercise the generated Windows commands against native shells when available."""

import asyncio
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

from scpy_installer import core
from scpy_installer.windows_shell import batch_script, powershell_command


def test_powershell_arguments_are_always_literal():
    result = powershell_command([r"C:\SCP&test\python.exe", "Jean Doe", "it's $HOME", "%PATH%"])
    assert result == "& 'C:\\SCP&test\\python.exe' 'Jean Doe' 'it''s $HOME' '%PATH%'"


def test_batch_paths_are_quoted_and_expansion_is_disabled():
    result = batch_script([r"C:\SCP&test\python.exe", r"C:\100%!étude\bridge.py"], forward_arguments=True)
    assert '"C:\\SCP&test\\python.exe" "C:\\100%%!étude\\bridge.py" %*' in result
    assert "DisableDelayedExpansion" in result
    assert "chcp 65001" in result


def private_python(root):
    scripts = root / "env/Scripts"
    scripts.mkdir(parents=True)
    shutil.copyfile(sys.executable, scripts / "python.exe")
    return scripts / "python.exe"








@pytest.mark.skipif(sys.platform != "win32", reason="Exercise real Windows PowerShell")
def test_powershell_command_executes_literal_paths_and_arguments(tmp_path):
    root = tmp_path / "Jean Doe & l'étude $HOME"
    python = private_python(root)
    script = root / "capture.py"
    script.write_text(
        'import json,sys\nfrom pathlib import Path\nPath(__file__).with_name("argv.json").write_text(json.dumps(sys.argv[1:]), encoding="utf-8")\n',
        encoding="utf-8",
    )
    arguments = ["space value", "it's literal", "$HOME & %PATH% ! test"]
    shell = shutil.which("powershell.exe")
    assert shell is not None, "Windows qualification requires PowerShell"
    subprocess.run([shell, "-NoProfile", "-NonInteractive", "-Command", powershell_command([python, script, *arguments])],
                   env=dict(os.environ, PYTHONHOME=sys.base_prefix), check=True, timeout=30, capture_output=True)
    assert json.loads((root / "argv.json").read_text(encoding="utf-8")) == arguments
