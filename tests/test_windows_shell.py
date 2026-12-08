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
from scpy_installer.connection import check_connector
from scpy_installer.connectors import STATE_KIND, _opencode_wrapper
from scpy_installer.launcher import connector_command, workspace_environment
from scpy_installer.windows_agents import install_windows_commands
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


def test_batch_subprocess_keeps_paths_and_metacharacters_in_environment():
    arguments = [r"C:\SCP&test^100%!étude(test)\opencode.cmd", "auth", "login"]
    env = {"COMSPEC": r"C:\Windows\System32\cmd.exe"}
    result = connector_command(arguments, env, system="win32")
    assert result.endswith('""%SCP_CONNECTOR_ARG_0%" "%SCP_CONNECTOR_ARG_1%" "%SCP_CONNECTOR_ARG_2%""')
    assert env["SCP_CONNECTOR_ARG_0"] == arguments[0]
    assert arguments[0] not in result
    assert "/v:off" in result
    assert connector_command(arguments, {}, system="linux") == arguments
    native = [r"C:\SCP&test\program.exe", "--version"]
    assert connector_command(native, {}, system="win32") == native


@pytest.mark.parametrize("value", ['bad"quote', "line\nbreak", "carriage\rreturn", "nul\0byte"])
def test_batch_subprocess_refuses_values_that_escape_literal_arguments(value):
    with pytest.raises(ValueError, match="Unsupported"):
        connector_command(["agent.cmd", value], {}, system="win32")


@pytest.mark.skipif(sys.platform != "win32", reason="Exercise real Windows connector check, login and ACP launch")
@pytest.mark.parametrize("name", ["SCP&test", "SCP^100%!étude(test)"])
def test_opencode_wrapper_runs_from_metacharacter_root(tmp_path, name, monkeypatch):
    root = tmp_path / name
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(root / "env")], check=True, timeout=60)
    program = root / "connectors/npm/node_modules/opencode-ai/bin/opencode.exe"
    program.parent.mkdir(parents=True)
    shutil.copyfile(sys.executable, program)
    (program.parent / "pyvenv.cfg").write_text(f"home = {sys.base_prefix}\ninclude-system-site-packages = false\n", encoding="utf-8")
    (program.parent.parent / "package.json").write_text(json.dumps({"name": "opencode-ai", "bin": {"opencode": "bin/opencode.exe"}}), encoding="utf-8")
    _opencode_wrapper(root)
    (root / "workspace").mkdir()
    (root / core.MARKER).write_text(json.dumps({"kind": core.KIND, "id": uuid.uuid4().hex, "root": str(root), "status": "ready"}), encoding="utf-8")
    (root / "connectors/state.json").write_text(json.dumps({"kind": STATE_KIND, "agents": ["opencode"], "status": "ready"}), encoding="utf-8")
    installed_launcher = Path(__file__).parents[1] / "src/scpy_installer/launcher.py"
    shutil.copyfile(installed_launcher, root / "start.py")
    assert "Local connector is ready" in check_connector(root, "opencode")
    script = 'import json,sys\nfrom pathlib import Path\nPath(__file__).with_suffix(".json").write_text(json.dumps(sys.argv[1:]), encoding="utf-8")\n'
    (root / "workspace/auth").write_text(script, encoding="utf-8")
    (root / "workspace/acp").write_text(script, encoding="utf-8")
    python = root / "env/Scripts/python.exe"
    env = workspace_environment(root)
    subprocess.run([str(python), str(root / "start.py"), "--agent-login", "opencode"], env=env,
                   cwd=root / "workspace", check=True, timeout=30, capture_output=True)
    assert json.loads((root / "workspace/auth.json").read_text(encoding="utf-8")) == ["login"]

    uv = shutil.which("uv")
    assert uv is not None, "Windows qualification requires the installer uv dependency"
    env = workspace_environment(root)
    def run(command, environment):
        subprocess.run([str(value) for value in command], env=environment, check=True, timeout=60, capture_output=True)
    install_windows_commands(root, ["opencode-ai@1.19.6"], uv, run, env)
    assert shutil.which("opencode", path=env["PATH"]).casefold().endswith("opencode.exe")
    assert "Local connector is ready" in check_connector(root, "opencode")
    subprocess.run([str(python), str(root / "start.py"), "--agent-login", "opencode"], env=env,
                   cwd=root / "workspace", check=True, timeout=30, capture_output=True)
    assert json.loads((root / "workspace/auth.json").read_text(encoding="utf-8")) == ["login"]

    async def start_acp_process():
        process = await asyncio.create_subprocess_exec("opencode", "acp", env=env, cwd=root / "workspace",
                                                     stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        _, errors = await asyncio.wait_for(process.communicate(), timeout=30)
        assert process.returncode == 0, errors

    monkeypatch.setenv("PATH", env["PATH"])
    asyncio.run(start_acp_process())
    assert json.loads((root / "workspace/acp.json").read_text(encoding="utf-8")) == []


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
