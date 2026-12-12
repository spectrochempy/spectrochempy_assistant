"""Exercise verification failures without claiming native macOS qualification."""

import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def signing():
    script = Path(__file__).parents[1] / "scripts/macos_signing.py"
    spec = importlib.util.spec_from_file_location("desktop_macos_signing", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def bundle(tmp_path):
    app = tmp_path / "Assistant.app"
    # Native code under Resources must be checked, not just Electron's executable.
    for name in (
        "MacOS/assistant", "Resources/controller/controller",
        "Resources/controller/_internal/python.so", "Resources/controller/_internal/bin/uv",
    ):
        path = app / "Contents" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(bytes.fromhex("cffaedfe") + b"native fixture")
    (app / "Contents/Resources/home.html").write_text("Home")
    return app


def codesign_stub(monkeypatch, signing, seal="Signature=adhoc\nSealed Resources version=2"):
    commands = []

    def run(command, **kwargs):
        commands.append(command)
        assert kwargs["check"] is True
        assert kwargs["timeout"] > 0
        return SimpleNamespace(stdout="", stderr=seal)

    monkeypatch.setattr(signing.subprocess, "run", run)
    return commands


def test_verifies_embedded_python_uv_and_app_resources_without_resigning(signing, bundle, monkeypatch):
    commands = codesign_stub(monkeypatch, signing)
    assert signing.verify_bundle(bundle) == {"mode": "ad-hoc", "verified": True, "native_files": 4}
    verified = [Path(command[-1]) for command in commands if "--verify" in command]
    assert set(verified) == {bundle, *(
        path for path in (bundle / "Contents").rglob("*") if path.is_file() and path.suffix != ".html"
    )}
    assert "--deep" in commands[0] and "--strict" in commands[0]
    assert all("--sign" not in command and "--force" not in command for command in commands)


@pytest.mark.parametrize("seal", [
    "Signature=adhoc\nflags=adhoc,linker-signed\nSealed Resources version=2",
    "Signature=adhoc\nSealed Resources=none",
    "Authority=Developer ID Application\nSealed Resources version=2",
])
def test_rejects_linker_only_unsealed_or_wrong_identity(signing, bundle, monkeypatch, seal):
    codesign_stub(monkeypatch, signing, seal)
    with pytest.raises(ValueError, match="sealed resources"):
        signing.verify_bundle(bundle)


@pytest.mark.parametrize("broken", ["Assistant.app", "python.so"])
def test_verification_failure_aborts_for_outer_app_or_embedded_library(
    signing, bundle, monkeypatch, broken,
):
    commands = codesign_stub(monkeypatch, signing)
    stub = signing.subprocess.run

    def run(command, **kwargs):
        if "--verify" in command and Path(command[-1]).name == broken:
            raise subprocess.CalledProcessError(1, command)
        return stub(command, **kwargs)

    monkeypatch.setattr(signing.subprocess, "run", run)
    with pytest.raises(subprocess.CalledProcessError):
        signing.verify_bundle(bundle)
    assert not any("--sign" in command for command in commands)


def test_rejects_empty_native_payload(signing, tmp_path, monkeypatch):
    app = tmp_path / "Empty.app"
    (app / "Contents").mkdir(parents=True)
    codesign_stub(monkeypatch, signing)
    with pytest.raises(ValueError, match="no verified Mach-O"):
        signing.verify_bundle(app)
