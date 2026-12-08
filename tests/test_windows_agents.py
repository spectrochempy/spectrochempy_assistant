"""Private native launchers preserve argv and track their own install/removal."""

import json
import zipfile

import pytest

from scpy_installer.windows_agents import command_map, install_windows_commands, make_wheel


def package(root, name, bins):
    folder = root / "connectors/npm/node_modules" / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "package.json").write_text(json.dumps({"name": name, "bin": bins}), encoding="utf-8")
    for value in bins.values():
        path = folder / value
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("// private package entry point\n", encoding="utf-8")
    return folder


def test_maps_node_agents_and_opencode_without_batch_shells(tmp_path):
    package(tmp_path, "@openai/codex", {"codex": "bin/codex.js"})
    package(tmp_path, "opencode-ai", {"opencode": "bin/opencode.exe"})
    commands = command_map(tmp_path, ["@openai/codex@0.172.0", "opencode-ai@1.19.6"])
    assert commands["codex"] == ["connectors/node/node.exe", "connectors/npm/node_modules/@openai/codex/bin/codex.js"]
    assert commands["opencode"] == ["env/Scripts/python.exe", "connectors/opencode_bridge.py"]
    wheel = make_wheel(tmp_path / "wheels", commands)
    with zipfile.ZipFile(wheel) as archive:
        entry = next(name for name in archive.namelist() if name.endswith("entry_points.txt"))
        assert "codex = " in archive.read(entry).decode()
        assert "opencode = " in archive.read(entry).decode()


def test_package_entry_outside_its_directory_is_rejected(tmp_path):
    folder = package(tmp_path, "demo", {})
    (folder.parent / "outside.js").write_text("// do not execute\n")
    (folder / "package.json").write_text(json.dumps({"bin": {"demo": "../outside.js"}}))
    with pytest.raises(ValueError, match="Invalid private agent entry"):
        command_map(tmp_path, ["demo@1"])


def test_install_update_and_remove_only_owned_native_launchers(tmp_path):
    package(tmp_path, "demo", {"demo": "bin/demo.js"})
    scripts = tmp_path / "env/Scripts"
    scripts.mkdir(parents=True)
    (scripts / "demo.exe").write_bytes(b"native console launcher")
    target = tmp_path / "connectors/bin"
    target.mkdir()
    (target / "personal.exe").write_bytes(b"keep")
    calls = []
    run = lambda command, env: calls.append([str(part) for part in command])
    install_windows_commands(tmp_path, ["demo@1"], "uv", run, {}, system="nt")
    assert (target / "demo.exe").read_bytes() == b"native console launcher"
    assert "--no-deps" in calls[0]
    (scripts / "demo.exe").write_bytes(b"updated console launcher")
    install_windows_commands(tmp_path, ["demo@2"], "uv", run, {}, system="nt")
    assert (target / "demo.exe").read_bytes() == b"updated console launcher"
    install_windows_commands(tmp_path, [], "uv", run, {}, system="nt")
    assert "uninstall" in calls[-1]
    assert not (target / "demo.exe").exists()
    assert not (tmp_path / "connectors/windows-launchers.json").exists()
    assert (target / "personal.exe").read_bytes() == b"keep"


def test_other_platforms_do_not_install_windows_launchers(tmp_path):
    install_windows_commands(tmp_path, ["not-installed@1"], "uv", lambda *args: pytest.fail("No install on POSIX"), {}, system="posix")
    assert not list(tmp_path.iterdir())


def test_existing_entry_point_does_not_change_when_another_agent_is_added(tmp_path):
    def entry(wheel, command):
        with zipfile.ZipFile(wheel) as archive:
            path = next(name for name in archive.namelist() if name.endswith("entry_points.txt"))
            return next(line for line in archive.read(path).decode().splitlines() if line.startswith(command + " = "))
    original = make_wheel(tmp_path / "first", {"opencode": ["env/Scripts/python.exe", "connectors/opencode_bridge.py"]})
    extended = make_wheel(tmp_path / "second", {"codex": ["connectors/node/node.exe", "codex.js"], "opencode": ["env/Scripts/python.exe", "connectors/opencode_bridge.py"]})
    assert entry(original, "opencode") == entry(extended, "opencode")
