import importlib.util
import json
import zipfile
from pathlib import Path

import pytest


@pytest.fixture
def collector(tmp_path, monkeypatch):
    scripts = Path(__file__).parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(scripts))
    spec = importlib.util.spec_from_file_location("collect_assistant_release", scripts / "collect_desktop_release.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    root = tmp_path / "source"
    (root / "desktop").mkdir(parents=True)
    (root / "desktop/package.json").write_text(json.dumps({"version": "0.1.0-alpha.2"}))
    monkeypatch.setattr(module, "ROOT", root)
    return module


@pytest.fixture
def builds(tmp_path, collector):
    source = tmp_path / "builds"
    for artifact, (suffix, platform, architectures) in collector.TARGETS.items():
        folder = source / artifact
        (folder / "desktop-artifacts").mkdir(parents=True)
        (folder / "desktop-results").mkdir()
        build = {"version": "0.1.0-alpha.2", "platform": platform,
                 "architecture": sorted(architectures)[0], "source_commit": "a" * 40,
                 "source_dirty": False, "upstream": "pinned", "electron": "42.5.0",
                 "builder": "26.15.7"}
        if platform == "darwin":
            build.update(signed=True, publisher_signed=False, notarized=False,
                         macos_signing={"mode": "ad-hoc", "verified": True, "native_files": 5})
        (folder / "desktop-artifacts/desktop-build.json").write_text(json.dumps(build))
        smoke = {**collector.SMOKE_EXPECTED, "linuxPackage": Path(suffix).suffix[1:],
                 "arch": "arm64" if "arm64" in architectures else "x64", "platform": platform}
        (folder / "desktop-results/result.json").write_text(json.dumps(smoke))
        installer = folder / "desktop-artifacts" / f"spectrochempy_assistant_0.1.0-alpha.2_{suffix}"
        installer.write_bytes(artifact.encode())
        record = collector.file_record(installer)
        installer.with_suffix(installer.suffix + ".sha256").write_text(f"{record['sha256']}  {installer.name}\n")
    return source


def test_collects_eight_checked_installers_with_assistant_tag(tmp_path, builds, collector):
    output = tmp_path / "release"
    collector.collect(builds, output, "a" * 40)
    manifest = json.loads((output / "build-manifest.json").read_text())
    assert manifest["tag"] == "spectrochempy_assistant-v0.1.0-alpha.2"
    assert len(manifest["assets"]) == 8
    for record in manifest["assets"]:
        assert collector.file_record(output / record["name"]) == {key: record[key] for key in ("name", "sha256", "size")}
    assert len((output / "SHA256SUMS").read_text().splitlines()) == 9


@pytest.fixture
def release_checkout(collector, monkeypatch):
    commands = {("rev-parse", "HEAD"): "a" * 40, ("status", "--porcelain"): ""}
    monkeypatch.setattr(collector.subprocess, "check_output",
                        lambda command, **options: commands[tuple(command[1:])])
    return commands


def test_release_collects_versioned_extension_with_checksum(tmp_path, builds, collector, release_checkout):
    (collector.ROOT / "pyproject.toml").write_text('[project]\nversion = "0.1.0a2"\n')
    output = tmp_path / "release"
    collector.collect(builds, output, "a" * 40, include_lab_wheel=True)
    manifest = json.loads((output / "build-manifest.json").read_text())
    extension = manifest["extension"]
    name = "spectrochempy_assistant_lab-0.1.0a2-py3-none-any.whl"
    assert extension == collector.file_record(output / name)
    assert f"{extension['sha256']}  {name}" in (output / "SHA256SUMS").read_text().splitlines()
    with zipfile.ZipFile(output / name) as wheel:
        assert b"Version: 0.1.0a2\n" in wheel.read("spectrochempy_assistant_lab-0.1.0a2.dist-info/METADATA")


def test_release_rejects_mismatched_extension_version(tmp_path, builds, collector, release_checkout):
    (collector.ROOT / "pyproject.toml").write_text('[project]\nversion = "0.1.0b1"\n')
    output = tmp_path / "release"
    with pytest.raises(ValueError, match="versions differ"):
        collector.collect(builds, output, "a" * 40, include_lab_wheel=True)
    assert not output.exists()


@pytest.mark.parametrize("command,answer", [
    (("rev-parse", "HEAD"), "b" * 40),
    (("status", "--porcelain"), "?? changed_file"),
])
def test_release_rejects_different_wheel_source(tmp_path, builds, collector, release_checkout, command, answer):
    release_checkout[command] = answer
    output = tmp_path / "release"
    with pytest.raises(ValueError, match="exact release commit"):
        collector.collect(builds, output, "a" * 40, include_lab_wheel=True)
    assert not output.exists()


@pytest.mark.parametrize("failure", ["source", "smoke", "arch", "format", "digest", "missing_target"])
def test_rejects_unqualified_collection_without_creating_output(tmp_path, builds, collector, failure):
    folder = builds / "desktop-preview-Linux-X64"
    if failure == "source":
        path = folder / "desktop-artifacts/desktop-build.json"
        record = json.loads(path.read_text())
        record["source_commit"] = "b" * 40
        path.write_text(json.dumps(record))
    elif failure == "smoke":
        path = folder / "desktop-results/result.json"
        record = json.loads(path.read_text())
        record["fixtureStudyCreated"] = False
        path.write_text(json.dumps(record))
    elif failure == "arch":
        path = builds / "desktop-preview-Windows-ARM64/desktop-results/result.json"
        path.write_text((builds / "desktop-preview-Windows-X64/desktop-results/result.json").read_text())
    elif failure == "format":
        path = builds / "desktop-preview-Linux-X64-AppImage/desktop-results/result.json"
        path.write_text((folder / "desktop-results/result.json").read_text())
    elif failure == "digest":
        next((folder / "desktop-artifacts").glob("*.deb")).write_bytes(b"changed")
    else:
        (builds / "desktop-preview-macOS-X64").rename(tmp_path / "absent-target")
    output = tmp_path / "release"
    with pytest.raises(ValueError):
        collector.collect(builds, output, "a" * 40)
    assert not output.exists()


@pytest.mark.parametrize("architecture", ["ARM64", "X64"])
@pytest.mark.parametrize("failure", ["missing", "unverified", "no_native_code", "publisher"])
def test_rejects_mac_artifact_without_qualified_ad_hoc_seal(
    tmp_path, builds, collector, architecture, failure,
):
    path = builds / f"desktop-preview-macOS-{architecture}/desktop-artifacts/desktop-build.json"
    record = json.loads(path.read_text())
    if failure == "missing":
        del record["macos_signing"]
    elif failure == "unverified":
        record["macos_signing"]["verified"] = False
    elif failure == "no_native_code":
        record["macos_signing"]["native_files"] = 0
    else:
        record["publisher_signed"] = True
    path.write_text(json.dumps(record))
    output = tmp_path / "release"
    with pytest.raises(ValueError, match="ad-hoc seal"):
        collector.collect(builds, output, "a" * 40)
    assert not output.exists()
