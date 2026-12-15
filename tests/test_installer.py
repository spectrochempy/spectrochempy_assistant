"""Check filesystem preservation and native launcher generation without downloads."""

import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

from scpy_installer.app import uninstall_candidate
from scpy_installer.core import ASSETS
from scpy_installer.core import KIND
from scpy_installer.core import MARKER
from scpy_installer.core import Installer
from scpy_installer.core import uninstall
from scpy_installer.core import validate_destination
from scpy_installer.core import write_launchers
from scpy_installer.launcher import workspace_environment


def test_initial_runtime_installation_never_builds_dependencies(tmp_path, monkeypatch):
    from scpy_installer import core

    calls = []
    installer = Installer(tmp_path / "new", uv=tmp_path / "unused-uv", shortcut=False, emit=lambda _: None)

    def run(command, env, *, capture=False):
        calls.append([str(part) for part in command])
        return "spectrochempy==1.4.0\n" if capture else ""

    monkeypatch.setattr(installer, "run_command", run)
    monkeypatch.setattr(core, "ensure_save_bridge", lambda *a, **k: None)
    installer.run()
    runtime = next(command for command in calls if command[2:4] == ["pip", "install"])
    assert runtime[runtime.index("--only-binary") + 1] == ":all:"
    assert not any("jupyter-ai" in requirement for requirement in runtime)
    assert json.loads((installer.root / MARKER).read_text())["status"] == "ready"


def test_refuses_nonempty_destination_without_changes(tmp_path):
    user_file = tmp_path / "measurement.spa"
    user_file.write_bytes(b"unique measurement")
    with pytest.raises(ValueError, match="not empty"):
        validate_destination(tmp_path)
    assert user_file.read_bytes() == b"unique measurement"
    assert list(tmp_path.iterdir()) == [user_file]


def test_refuses_symlink_destination(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(target, target_is_directory=True)
    except OSError:
        pytest.skip("Symlinks not available on this platform")
    with pytest.raises(ValueError, match="symbolic link"):
        validate_destination(alias)


@pytest.mark.parametrize("destination", [Path.home(), Path(Path.cwd().anchor)])
def test_refuses_home_or_filesystem_root(destination):
    with pytest.raises(ValueError, match="subdirectory"):
        validate_destination(destination)


def test_checks_destination_again_at_install_time(tmp_path):
    destination = tmp_path / "new"
    installer = Installer(destination, uv=tmp_path / "unused-uv")
    destination.mkdir()
    user_file = destination / "new-measurement"
    user_file.write_text("keep")
    with pytest.raises(ValueError, match="not empty"):
        installer.run()
    assert user_file.read_text() == "keep"
    assert not (destination / MARKER).exists()


def test_failure_is_recorded_and_unrelated_paths_are_untouched(tmp_path, monkeypatch):
    installer = Installer(tmp_path / "new", uv=tmp_path / "unused-uv")

    def fail(manifest):
        raise RuntimeError("network unavailable")

    monkeypatch.setattr(installer, "_install", fail)
    with pytest.raises(RuntimeError, match="network unavailable"):
        installer.run()
    marker = json.loads((installer.root / MARKER).read_text())
    assert marker["status"] == "failed"
    assert (installer.root / "logs" / "installation.log").exists()


def test_uninstall_preserves_data_and_extra_user_files(tmp_path):
    root = tmp_path / "installation"
    root.mkdir()
    marker = {
        "kind": KIND, "root": str(root.resolve()), "id": uuid.uuid4().hex,
        "status": "ready", "menu_shortcut": False,
    }
    (root / MARKER).write_text(json.dumps(marker))
    for directory in ("env", "python", "config", "workspace"):
        (root / directory).mkdir()
        (root / directory / "file").write_text(directory)
    (root / "another-notebook.ipynb").write_text("user content")
    saved = uninstall(root)
    assert (saved / "file").read_text() == "workspace"
    assert (root / "another-notebook.ipynb").read_text() == "user content"
    assert not (root / "env").exists()
    assert not (root / "python").exists()
    assert json.loads((root / MARKER).read_text())["status"] == "uninstalled"


def test_uninstall_rejects_unrecognized_directory(tmp_path):
    (tmp_path / MARKER).write_text(json.dumps({"kind": "other software"}))
    protected = tmp_path / "env"
    protected.mkdir()
    (protected / "file").write_text("keep")
    with pytest.raises(ValueError, match="recognized"):
        uninstall(tmp_path)
    assert (protected / "file").read_text() == "keep"


def test_workspace_environment_ignores_foreign_python_settings(tmp_path):
    original = {"PYTHONPATH": "/foreign", "VIRTUAL_ENV": "/foreign", "KEEP": "yes"}
    env = workspace_environment(tmp_path, base=original)
    assert "PYTHONPATH" not in env
    assert "VIRTUAL_ENV" not in env
    assert env["KEEP"] == "yes"
    assert env["JUPYTER_CONFIG_DIR"] == str(tmp_path / "config" / "jupyter")
    assert original["PYTHONPATH"] == "/foreign"


def test_linux_launcher_handles_spaces_quotes_and_percent(tmp_path, monkeypatch):
    monkeypatch.setattr("sys.platform", "linux")
    root = tmp_path / "SpectroChemPy l'essai 100%"
    root.mkdir()
    write_launchers(root, uuid.uuid4().hex, False)
    shell = shutil.which("sh")
    if not shell:
        pytest.skip("POSIX shell unavailable on this host")
    subprocess.run([shell, "-n", str(root / "Launch SpectroChemPy Assistant.sh")], check=True)
    desktop = (root / "Launch SpectroChemPy Assistant.desktop").read_text()
    assert "100%%" in desktop
    assert "Terminal=false" in desktop
    icon_value = str(root / "bin/scpy.png").replace("\\", "\\\\")
    assert f"Icon={icon_value}" in desktop
    assert (root / "bin/scpy.png").read_bytes() == (ASSETS / "scpy.png").read_bytes()


@pytest.mark.parametrize("system,filename", [
    ("win32", "Launch SpectroChemPy Assistant.cmd"),
    ("darwin", "Launch SpectroChemPy Assistant.command"),
])
def test_native_launcher_other_platforms(tmp_path, monkeypatch, system, filename):
    monkeypatch.setattr("sys.platform", system)
    root = tmp_path / "Workspace with spaces"
    root.mkdir()
    write_launchers(root, uuid.uuid4().hex, False)
    text = (root / filename).read_text()
    assert "start.py" in text
    assert "Workspace with spaces" in text


def test_uninstall_missing_record_has_actionable_error_and_keeps_files(tmp_path):
    installer_folder = tmp_path / "dist"
    installer_folder.mkdir()
    protected = installer_folder / "env"
    protected.mkdir()
    (protected / "file").write_text("keep")
    with pytest.raises(ValueError, match="folder containing the setup executable"):
        uninstall(installer_folder)
    assert (protected / "file").read_text() == "keep"


@pytest.mark.parametrize("record", ["not JSON", "[]", '{"kind": "other software"}'])
def test_uninstall_invalid_record_keeps_software(tmp_path, record):
    (tmp_path / MARKER).write_text(record)
    (tmp_path / "env").mkdir()
    with pytest.raises(ValueError):
        uninstall(tmp_path)
    assert (tmp_path / "env").is_dir()


def test_uninstall_selects_known_installation_instead_of_setup_folder(tmp_path):
    root = tmp_path / "SpectroChemPy-Workspace"
    root.mkdir()
    marker = {
        "kind": KIND, "root": str(root.resolve()), "id": uuid.uuid4().hex,
        "status": "ready", "menu_shortcut": False,
    }
    (root / MARKER).write_text(json.dumps(marker))
    setup_folder = tmp_path / "dist"
    setup_folder.mkdir()
    assert uninstall_candidate(root, setup_folder) == root
    assert uninstall_candidate(None, root) == root
    assert uninstall_candidate(None, setup_folder) is None


def test_repeated_uninstall_does_not_remove_later_user_files(tmp_path):
    marker = {
        "kind": KIND, "root": str(tmp_path.resolve()), "id": uuid.uuid4().hex,
        "status": "uninstalled", "menu_shortcut": False,
    }
    (tmp_path / MARKER).write_text(json.dumps(marker))
    (tmp_path / "env").mkdir()
    (tmp_path / "env/user-file").write_text("keep")
    with pytest.raises(ValueError, match="already been removed"):
        uninstall(tmp_path)
    assert (tmp_path / "env/user-file").read_text() == "keep"


@pytest.mark.skipif(sys.platform != "win32", reason="Exercise real cmd.exe and Windows Python")
@pytest.mark.parametrize("name", ["SCP&test", "SCP^100%!étude(test)"])
def test_windows_batch_launcher_executes_from_metacharacter_root(tmp_path, name):
    root = tmp_path / name
    scripts = root / "env/Scripts"
    scripts.mkdir(parents=True)
    shutil.copyfile(sys.executable, scripts / "python.exe")
    (root / "start.py").write_text(
        'from pathlib import Path\nPath(__file__).with_name("launched.txt").write_text("ok", encoding="utf-8")\n',
        encoding="utf-8",
    )
    write_launchers(root, uuid.uuid4().hex, False)
    env = dict(os.environ, PYTHONHOME=sys.base_prefix,
               SCP_TEST_LAUNCHER=str(root / "Launch SpectroChemPy Assistant.cmd"))
    command = subprocess.list2cmdline([os.environ.get("COMSPEC", "cmd.exe"), "/d", "/v:off", "/s", "/c"])
    command += ' ""%SCP_TEST_LAUNCHER%""'
    subprocess.run(command, env=env, check=True, timeout=30, capture_output=True)
    assert (root / "launched.txt").read_text(encoding="utf-8") == "ok"


def test_managed_chat_settings_overlay_preserves_existing_jupyter_config(tmp_path, monkeypatch):

    from scpy_installer.launcher import retire_managed_chat
    from traitlets.config.loader import PyFileConfigLoader

    marker = tmp_path / MARKER
    settings = tmp_path / "custom-settings"
    settings.mkdir()
    original = settings / "page_config.json"
    original.write_bytes(b'{"disabledExtensions":{"other-extension":true}}')
    overlay = tmp_path / "process-settings"
    env = {"JUPYTER_CONFIG_PATH": str(settings)}
    marker.write_text('{"ai":false}')
    retire_managed_chat(tmp_path, overlay, env)
    assert not overlay.exists()

    overlay.mkdir()
    marker.write_text('{"ai":true}')
    config = tmp_path / "config/jupyter"
    config.mkdir(parents=True)
    python_settings = config / "jupyter_server_config.py"
    python_settings.write_text(
        "c.ServerApp.jpserver_extensions = {'jupyterlab_chat': True, 'third_party': True}\n"
        "c.ServerApp.port_retries = 4\n"
    )
    json_settings = config / "jupyter_server_config.json"
    json_settings.write_text('{"ServerApp":{"port_retries":8}}')
    saved = [file.read_bytes() for file in (python_settings, json_settings)]
    wrapper = retire_managed_chat(tmp_path, overlay, env)
    assert env["JUPYTER_CONFIG_PATH"].split(os.pathsep) == [str(overlay), str(settings)]
    monkeypatch.delenv("SCPY_MANAGED_CHAT_RETIRED", raising=False)
    server = PyFileConfigLoader(wrapper.name, path=str(wrapper.parent)).load_config().ServerApp
    assert os.environ["SCPY_MANAGED_CHAT_RETIRED"] == "1"
    monkeypatch.delenv("SCPY_MANAGED_CHAT_RETIRED")
    assert server.port_retries == 8
    assert not server.jpserver_extensions["jupyter_ai_jupyternaut"]
    assert not server.jpserver_extensions["jupyterlab_chat"]
    assert server.jpserver_extensions["third_party"]
    assert [file.read_bytes() for file in (python_settings, json_settings)] == saved
    page = json.loads((overlay / "labconfig/page_config.json").read_text())
    assert page["disabledExtensions"]["jupyterlab-chat-extension"] is True
    assert "other-extension" not in page["disabledExtensions"]
    assert original.read_bytes() == b'{"disabledExtensions":{"other-extension":true}}'


@pytest.mark.parametrize("backup_name", ["start.py.before-desktop", "start.py.before-chat-removal"])
def test_cli_migrates_each_supported_launcher(tmp_path, monkeypatch, backup_name):
    import hashlib

    from scpy_installer import core

    original = b"# known legacy launcher\n"
    launcher = tmp_path / "start.py"
    launcher.write_bytes(original)
    (tmp_path / "workspace").mkdir()
    (tmp_path / "logs").mkdir()
    monkeypatch.setitem(core.LEGACY_LAUNCHERS, hashlib.sha256(original).hexdigest(), backup_name)
    monkeypatch.setattr(core, "ensure_save_bridge", lambda _root: None)

    def start(args, **_kwargs):
        assert Path(args[1]).read_bytes() == Path(core.__file__).with_name("launcher.py").read_bytes()
        assert (tmp_path / backup_name).read_bytes() == original

    monkeypatch.setattr(core.subprocess, "Popen", start)
    core.launch(tmp_path, no_browser=True)


def test_command_interrupt_waits_for_child_before_returning_to_rollback(tmp_path):
    from scpy_installer.core import CommandRunner

    marker = tmp_path / "mutation-finished"
    child = (
        "import sys, time; from pathlib import Path; "
        "print('mutating', flush=True); time.sleep(0.35); Path(sys.argv[1]).touch()"
    )

    def interrupt(_):
        raise KeyboardInterrupt

    runner = CommandRunner(tmp_path, emit=interrupt)
    with pytest.raises(KeyboardInterrupt):
        runner.run_command([sys.executable, "-c", child, marker], dict(os.environ))
    assert marker.is_file()
