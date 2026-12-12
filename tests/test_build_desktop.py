"""The native build must verify its Mac payload before recording release evidence."""

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def builder(tmp_path, monkeypatch):
    scripts = Path(__file__).parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(scripts))
    spec = importlib.util.spec_from_file_location("desktop_builder", scripts / "build_desktop.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    upstream = tmp_path / "upstream"
    for relative, content in {
        "node_modules/electron/package.json": '{"version":"42.5.0"}',
        "node_modules/electron-builder/package.json": '{"version":"26.15.7"}',
        "build/out/main/labview/preload.js": "// fixture",
        "package.json": '{"dependencies":{}}', "yarn.lock": "", "LICENSE": "fixture",
    }.items():
        path = upstream / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    monkeypatch.setattr(module.subprocess, "check_output", lambda command, **kwargs:
                        "" if "status" in command else module.REVISION)
    monkeypatch.setattr(module.shutil, "which", lambda name: "/build/uv")
    return module, upstream


@pytest.mark.parametrize("platform", ["darwin", "linux", "win32"])
def test_native_build_checks_mac_seal_before_hashing_and_records_its_scope(
    builder, tmp_path, monkeypatch, platform,
):
    module, upstream = builder
    monkeypatch.setattr(module, "sys", SimpleNamespace(platform=platform, executable=sys.executable))
    output = tmp_path / "output"
    calls = []

    def run(command, **kwargs):
        if "--projectDir" in command:
            config = json.loads(Path(command[command.index("--config") + 1]).read_text())
            assert config["mac"]["identity"] == "-"
            assert config["mac"]["hardenedRuntime"] is True
            assert config["mac"]["strictVerify"] is True
            assert config["mac"]["notarize"] is False
            if platform == "darwin":
                (output / "mac-arm64/Assistant.app").mkdir(parents=True)
            (output / ("preview.dmg" if platform == "darwin" else "preview.exe")).write_bytes(b"fixture")

    def verify(app):
        calls.append(app)
        assert not list(output.glob("*.sha256"))
        assert not (output / "desktop-build.json").exists()
        return {"mode": "ad-hoc", "verified": True, "native_files": 4}

    monkeypatch.setattr(module.subprocess, "run", run)
    monkeypatch.setattr(module, "verify_bundle", verify)
    module.build(upstream, tmp_path / "work", output)
    record = json.loads((output / "desktop-build.json").read_text())
    assert bool(calls) is (platform == "darwin")
    assert record["signed"] is (platform == "darwin")
    assert record["publisher_signed"] is False and record["notarized"] is False
    assert (record["macos_signing"] is not None) is (platform == "darwin")
