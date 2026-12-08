"""Plugin requests must be explicit, constrained and discoverable."""

import json
import zipfile
from pathlib import Path

import pytest

from scpy_installer import core
from scpy_installer import plugins
from scpy_installer.plugins import external_plugin
from scpy_installer.plugins import plugin_requests


@pytest.mark.parametrize("value", ["--index-url=bad", "git+https://example.test/repo", "../missing-folder", "name\n--option", ""])
def test_external_plugin_rejects_options_urls_and_missing_paths(value):
    with pytest.raises(ValueError):
        external_plugin(value)


def test_external_plugin_accepts_package_and_local_project(tmp_path):
    assert external_plugin("my-plugin==1.0") == ("my-plugin==1.0", "my-plugin")
    (tmp_path / "pyproject.toml").write_text('[project]\nname="my-plugin"\n[project.entry-points."spectrochempy.plugins"]\ndemo="demo:Plugin"\n')
    assert external_plugin(str(tmp_path)) == (str(tmp_path), "my-plugin")


def test_local_project_must_declare_plugin_entrypoint(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\nname="ordinary-package"\n')
    with pytest.raises(ValueError, match="entry point"):
        external_plugin(tmp_path)


def test_local_wheel_plugin_metadata(tmp_path):
    wheel = tmp_path / "demo-1.0-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("demo-1.0.dist-info/METADATA", "Name: demo\nVersion: 1.0\n")
        archive.writestr("demo-1.0.dist-info/entry_points.txt", "[spectrochempy.plugins]\ndemo=demo:Plugin\n")
    assert external_plugin(wheel) == (str(wheel), "demo")


def test_official_selection_rejects_unknown_or_empty():
    with pytest.raises(ValueError, match="Unknown"):
        plugin_requests(["hypercomplex"])
    with pytest.raises(ValueError, match="Select"):
        plugin_requests([])


def test_dependency_conflict_stops_before_install_and_preserves_data(tmp_path, monkeypatch):
    root = tmp_path / "workspace"
    root.mkdir()
    for folder in ("workspace", "logs", "checks"):
        (root / folder).mkdir()
    (root / "workspace" / "measurement.spa").write_bytes(b"my spectrum")
    (root / core.MARKER).write_text(json.dumps({"kind": core.KIND, "id": "a" * 32, "root": str(root), "status": "ready"}))
    calls = []

    def run(self, command, env, *, capture=False):
        calls.append([str(part) for part in command])
        if "list" in command:
            return json.dumps([{"name": "spectrochempy", "version": "1.4.0"}, {"name": "numpy", "version": "2.4.0"}])
        if "--dry-run" in command:
            raise RuntimeError("Dependency conflict")
        pytest.fail("A conflicting plugin must not be installed")

    monkeypatch.setattr(core.CommandRunner, "run_command", run)
    with pytest.raises(RuntimeError, match="conflict"):
        plugins.install_plugins(root, ["iris"], uv=Path("unused"))
    assert len(calls) == 2
    assert "--constraint" in calls[1]
    assert (root / "checks" / "requirements-before-plugins.txt").read_text().startswith("spectrochempy==1.4.0")
    assert (root / "workspace" / "measurement.spa").read_bytes() == b"my spectrum"
    assert not (root / ".connectors-install.lock").exists()
