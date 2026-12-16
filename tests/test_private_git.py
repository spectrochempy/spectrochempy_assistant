"""Private Git must be verified, scoped to child processes and safely removable."""

import hashlib
import io
import json
import os
import tarfile
from types import SimpleNamespace

import pytest

from scpy_installer import private_git


@pytest.mark.parametrize("system,machine,expected", [
    ("Linux", "x86_64", "Linux-x64"), ("Linux", "aarch64", "Linux-arm64"),
    ("Darwin", "x86_64", "Darwin-x64"), ("Darwin", "arm64", "Darwin-arm64"),
    ("Windows", "AMD64", "Windows-x64"), ("Windows", "ARM64", "Windows-arm64"),
])
def test_private_git_platform_mapping(system, machine, expected):
    assert private_git.platform_key(system, machine) == expected


def test_existing_system_git_does_not_download_or_change_environment(tmp_path, monkeypatch):
    monkeypatch.setattr(private_git, "system_git", lambda env: "/usr/bin/git")
    env = {"PATH": "/usr/bin"}
    assert private_git.ensure_git(tmp_path, env, None) == "/usr/bin/git"
    assert env == {"PATH": "/usr/bin"}
    assert not (tmp_path / "tools").exists()


def test_private_git_scopes_environment_to_workspace(tmp_path):
    directory = tmp_path / "tools" / "git"
    before = dict(os.environ)
    env = {"PATH": "/host"}
    git = private_git.private_environment(tmp_path, directory, env, system="Linux", machine="x86_64")
    assert git == directory / "bin" / "git"
    assert env["PATH"].split(os.pathsep)[0] == str(directory / "bin")
    assert env["GIT_EXEC_PATH"] == str(directory / "libexec/git-core")
    assert env["GIT_CONFIG_GLOBAL"] == str(tmp_path / "config/git/config")
    assert dict(os.environ) == before


def test_checksum_mismatch_never_extracts_or_executes_git(tmp_path, monkeypatch):
    monkeypatch.setattr(private_git, "system_git", lambda env: None)
    monkeypatch.setattr(private_git, "platform_key", lambda: "Linux-x64")
    monkeypatch.setattr(private_git, "_download", lambda url, path: path.write_bytes(b"corrupt download"))
    runner = SimpleNamespace(emit=lambda text: None, run_command=lambda *args, **kwargs: pytest.fail("Corrupt archive must not execute"))
    with pytest.raises(RuntimeError, match="checksum mismatch"):
        private_git.ensure_git(tmp_path, {"PATH": ""}, runner)
    assert not (tmp_path / "tools/git").exists()


def test_archive_cannot_write_outside_private_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(private_git, "system_git", lambda env: None)
    monkeypatch.setattr(private_git, "platform_key", lambda: "Linux-x64")
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w:gz") as handle:
        info = tarfile.TarInfo("../../escape")
        info.size = 3
        handle.addfile(info, io.BytesIO(b"bad"))
    data = archive.getvalue()
    monkeypatch.setitem(private_git.PROFILE["archives"], "Linux-x64", {"url": "https://github.com/desktop/dugite-native/releases/download/test/git.tar.gz", "sha256": hashlib.sha256(data).hexdigest()})
    monkeypatch.setattr(private_git, "_download", lambda url, path: path.write_bytes(data))
    runner = SimpleNamespace(emit=lambda text: None, run_command=lambda *args, **kwargs: pytest.fail("Invalid archive must not execute"))
    with pytest.raises(tarfile.FilterError):
        private_git.ensure_git(tmp_path, {"PATH": ""}, runner)
    assert not (tmp_path / "escape").exists()


def test_removal_keeps_other_tools_and_user_files(tmp_path):
    directory = tmp_path / "tools/git"
    directory.mkdir(parents=True)
    (directory / "INSTALL.json").write_text(json.dumps({"kind": private_git.KIND}))
    (directory / "git").write_text("private git")
    sibling = tmp_path / "tools/user-tool"
    sibling.write_text("keep")
    private_git.remove_private_git(tmp_path)
    assert not directory.exists()
    assert sibling.read_text() == "keep"


def test_removal_keeps_unmanaged_folder(tmp_path):
    directory = tmp_path / "tools/git"
    directory.mkdir(parents=True)
    (directory / "user-file").write_text("keep")
    private_git.remove_private_git(tmp_path)
    assert (directory / "user-file").read_text() == "keep"


def test_macos_without_command_line_tools_does_not_invoke_git_stub(monkeypatch):
    monkeypatch.setattr(private_git.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(private_git.shutil, "which", lambda *args, **kwargs: "/usr/bin/git")
    commands = []

    def run(command, **kwargs):
        commands.append(command)
        return SimpleNamespace(returncode=1)

    monkeypatch.setattr(private_git.subprocess, "run", run)
    assert private_git.system_git({}) is None
    assert commands == [["/usr/bin/xcode-select", "-p"]]


@pytest.mark.parametrize("standalone,launcher", [(True, False), (False, True), (False, False)])
def test_macos_selected_xcode_is_not_proof_of_working_git(monkeypatch, standalone, launcher):
    tools = "/Library/Developer/CommandLineTools/usr/bin"
    standalone_git = os.path.join(tools, "git")
    env = {"PATH": "/usr/bin:/bin"}
    monkeypatch.setattr(private_git.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(private_git.shutil, "which", lambda *args, **kwargs: "/usr/bin/git")
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        if command[0] == "/usr/bin/xcode-select":
            return SimpleNamespace(returncode=0)
        if command[0] == standalone_git and not standalone:
            raise FileNotFoundError
        return SimpleNamespace(returncode=0 if command[0] == standalone_git or launcher else 1)

    monkeypatch.setattr(private_git.subprocess, "run", run)
    assert private_git.system_git(env) == (standalone_git if standalone else "/usr/bin/git" if launcher else None)
    assert env["PATH"] == (tools + os.pathsep if standalone else "") + "/usr/bin:/bin"
    assert (["/usr/bin/git", "--version"] in calls) is not standalone


def test_macos_respects_working_explicit_developer_directory(monkeypatch):
    monkeypatch.setattr(private_git.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(private_git.shutil, "which", lambda *args, **kwargs: "/usr/bin/git")
    env = {"DEVELOPER_DIR": "/custom/Developer", "PATH": "/usr/bin"}
    original = env.copy()
    commands = []

    def run(command, **kwargs):
        commands.append(command)
        assert kwargs["env"] == original
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(private_git.subprocess, "run", run)
    assert private_git.system_git(env) == "/usr/bin/git"
    assert commands == [["/usr/bin/xcode-select", "-p"], ["/usr/bin/git", "--version"]]
    assert env == original
