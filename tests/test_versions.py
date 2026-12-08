"""Published versions and development sources must be explicit and traceable."""

import json
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from scpy_installer.core import Installer
from scpy_installer.versions import build_development
from scpy_installer.versions import download_github
from scpy_installer.versions import validate_github_ref
from scpy_installer.versions import validate_selection


@pytest.mark.parametrize("value", ["--pre", "latest", "1.5.0 --index-url bad", "git+https://example.test"])
def test_rejects_non_version_requirements(value):
    with pytest.raises(ValueError, match="exact release"):
        validate_selection(version=value)


def test_accepts_exact_future_release_or_local_source(tmp_path):
    assert validate_selection(version="1.5.0") is None
    assert validate_selection(version="1.5.0rc1") is None
    (tmp_path / "pyproject.toml").write_text('[project]\nname="spectrochempy"\n')
    assert validate_selection(source=tmp_path) == tmp_path
    with pytest.raises(ValueError, match="not both"):
        validate_selection(version="1.5.0", source=tmp_path)


def test_source_must_be_spectrochempy_and_does_not_create_destination(tmp_path):
    source = tmp_path / "other"
    source.mkdir()
    (source / "pyproject.toml").write_text('[project]\nname="other-package"\n')
    destination = tmp_path / "installation"
    with pytest.raises(ValueError, match="SpectroChemPy source"):
        Installer(destination, scp_source=source, uv=Path("unused"))
    assert not destination.exists()


def test_development_build_keeps_actual_version_and_wheel_fingerprint(tmp_path, monkeypatch):
    monkeypatch.setattr("scpy_installer.versions.ensure_git", lambda *args: None)
    source = tmp_path / "source"
    source.mkdir()
    (source / "pyproject.toml").write_text('[project]\nname="spectrochempy"\n')
    root = tmp_path / "installation"
    root.mkdir()

    def build(command, env):
        output = root / "checks" / "source-wheels" / "spectrochempy-1.5.0.dev3-py3-none-any.whl"
        with zipfile.ZipFile(output, "w") as archive:
            archive.writestr("spectrochempy-1.5.0.dev3.dist-info/METADATA", "Name: spectrochempy\nVersion: 1.5.0.dev3\n")

    wheel, record = build_development(root, source, Path("uv"), Path("python"), SimpleNamespace(run_command=build), {"PATH": ""})
    assert record["version"] == "1.5.0.dev3"
    assert len(record["sha256"]) == 64
    assert wheel.is_file()
    assert json.loads((root / "SOURCE.json").read_text())["version"] == "1.5.0.dev3"


@pytest.mark.parametrize("value", ["--upload-pack=bad", "../branch", "ref;command", "", "bad ref", "branch//name"])
def test_github_ref_rejects_options_and_unsupported_characters(value):
    with pytest.raises(ValueError, match="GitHub branch"):
        validate_github_ref(value)


def test_github_source_accepts_missing_system_git_without_creating_destination(tmp_path, monkeypatch):
    monkeypatch.setattr("scpy_installer.core.shutil.which", lambda *args, **kwargs: None)
    destination = tmp_path / "installation"
    installer = Installer(destination, scp_github="master", uv=Path("unused"))
    assert installer.scp_github == "master"
    assert not destination.exists()


def test_github_download_pins_resolved_commit_before_checkout(tmp_path, monkeypatch):
    monkeypatch.setattr("scpy_installer.versions.ensure_git", lambda *args: "/git")
    commands = []
    revision = "a" * 40

    def run(command, env, *, capture=False):
        command = [str(part) for part in command]
        commands.append(command)
        assert env["GIT_TERMINAL_PROMPT"] == "0"
        if "rev-parse" in command:
            return revision + "\n"
        if "checkout" in command:
            directory = tmp_path / "cache" / "github-source"
            directory.mkdir(parents=True, exist_ok=True)
            (directory / "pyproject.toml").write_text('[project]\nname="spectrochempy"\n')
        return ""

    directory, record = download_github(tmp_path, "master", SimpleNamespace(run_command=run), {})
    assert record["requested_ref"] == "master"
    assert record["resolved_revision"] == revision
    assert commands[-1][-2:] == ["--detach", revision]
    assert "--tags" in commands[2]
    assert directory == tmp_path / "cache" / "github-source"


def test_github_selection_cannot_be_combined_with_published_release():
    with pytest.raises(ValueError, match="not both"):
        validate_selection(version="1.5.0", github_ref="master")
