"""Release drafts retain source identity, platform coverage and asset integrity."""

import importlib.util
import json
import os
import shutil
import stat
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location("assistant_release", Path(__file__).parents[1] / "scripts/release.py")
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)
VERSION = "0.1.0a1"
TAG = "v0.1.0-alpha.1"
SHA = "a" * 40
REPO = "spectrochempy/spectrochempy_assistant"


@pytest.mark.parametrize("version,tag", [(VERSION, TAG), ("0.2.0b2", "v0.2.0-beta.2"), ("1.0.0rc3", "v1.0.0-rc.3"), ("1.0.0", "v1.0.0")])
def test_tag_matches_python_version(version, tag):
    assert release.release_tag(version) == tag


@pytest.mark.parametrize("version", ["../escape", "0.1.0;echo bad", "v0.1.0", "0.1.0.dev0"])
def test_unsupported_version_cannot_be_a_release_tag(version):
    with pytest.raises(ValueError):
        release.release_tag(version)


def test_requested_tag_must_match_declared_version(tmp_path, monkeypatch):
    (tmp_path / "pyproject.toml").write_text('[project]\nversion="0.1.0a1"\n')
    monkeypatch.setattr(release, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="does not match"):
        release.source_info("v0.1.0-alpha.2")


@pytest.fixture
def builds(tmp_path):
    source = tmp_path / "builds"
    source.mkdir()
    for platform, arch, extension in [("linux", "x86_64", ".run"), ("windows", "x86_64", ".exe"), ("macos", "arm64", ".zip")]:
        name = f"SpectroChemPy-Assistant-{TAG}-{platform}-{arch}" + extension
        (source / name).write_bytes(("native " + platform).encode())
        files = [release.file_record(source / name)]
        if platform == "linux":
            for suffix in ("-py3-none-any.whl", ".tar.gz"):
                path = source / (f"spectrochempy_assistant-{VERSION}" + suffix)
                path.write_bytes(b"Python distribution")
                files.append(release.file_record(path))
        data = {"schema": 1, "platform": platform, "architecture": arch, "native": name,
                "version": VERSION, "tag": TAG, "source_sha": SHA, "files": files}
        (source / f"builder-{platform}-{arch}.json").write_text(json.dumps(data), encoding="utf-8")
    return source


@pytest.fixture
def bundle(tmp_path, builds):
    output = tmp_path / "release"
    release.collect_builds(builds, output, VERSION, TAG, SHA)
    return output


def test_collect_requires_matching_three_platforms_and_five_payloads(bundle):
    assert len(list(bundle.iterdir())) == 7
    release.verify_bundle(bundle, VERSION, TAG, SHA)
    info = json.loads((bundle / release.MANIFEST).read_text())
    assert {item["platform"] for item in info["builders"]} == {"linux", "windows", "macos"}
    assert info["source_sha"] == SHA


def test_tampered_asset_is_refused_before_output(builds, tmp_path):
    next(builds.glob("*.exe")).write_bytes(b"changed binary")
    output = tmp_path / "release"
    with pytest.raises(ValueError, match="integrity"):
        release.collect_builds(builds, output, VERSION, TAG, SHA)
    assert not output.exists()


def test_missing_platform_is_refused(builds, tmp_path):
    next(builds.glob("builder-macos-*.json")).unlink()
    with pytest.raises(ValueError, match="Linux, Windows and macOS"):
        release.collect_builds(builds, tmp_path / "release", VERSION, TAG, SHA)


def test_different_source_commit_is_refused(builds, tmp_path):
    path = next(builds.glob("builder-windows-*.json"))
    data = json.loads(path.read_text())
    data["source_sha"] = "b" * 40
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="different versions or source"):
        release.collect_builds(builds, tmp_path / "release", VERSION, TAG, SHA)


def test_output_directory_is_not_silently_overwritten(bundle):
    with pytest.raises(ValueError, match="not empty"):
        release.empty_directory(bundle)
    assert (bundle / release.MANIFEST).is_file()


def test_bundle_checksum_file_is_verified(bundle):
    (bundle / release.SUMS).write_text("altered checksums")
    with pytest.raises(ValueError, match="SHA256SUMS"):
        release.verify_bundle(bundle, VERSION, TAG, SHA)


@pytest.mark.skipif(os.name == "nt", reason="POSIX application executable modes and symlinks")
def test_mac_archive_retains_executable_and_internal_symlink(tmp_path):
    app = tmp_path / "SpectroChemPy-Assistant.app"
    executable = app / "Contents/MacOS/SpectroChemPy-Assistant"
    executable.parent.mkdir(parents=True)
    executable.write_bytes(b"Mac executable")
    executable.chmod(0o755)
    (app / "current").symlink_to("Contents/MacOS/SpectroChemPy-Assistant")
    archive = tmp_path / "macos.zip"
    release.archive_app(app, archive)
    with zipfile.ZipFile(archive) as reader:
        assert (reader.getinfo("SpectroChemPy-Assistant.app/Contents/MacOS/SpectroChemPy-Assistant").external_attr >> 16) & 0o111
        link = reader.getinfo("SpectroChemPy-Assistant.app/current")
        assert stat.S_ISLNK(link.external_attr >> 16)
        assert reader.read(link).decode() == "Contents/MacOS/SpectroChemPy-Assistant"


def draft_backend(monkeypatch, bundle, *, private=True, existing=None, commit=None):
    calls = []
    draft = {"isDraft": True, "isPrerelease": True, "tagName": TAG, "assets": [], "url": "https://github.com/owner/repo/releases/tag/draft"}
    views = [existing, draft, draft]
    def gh(arguments, *, missing=False, payload=None):
        calls.append((arguments, payload))
        if arguments[0] == "release":
            return views.pop(0)
        if arguments[-1] == f"repos/{REPO}":
            return {"full_name": REPO, "private": private, "archived": False}
        if "/git/ref/tags/" in arguments[-1]:
            return None if commit is None else {"object": {"type": "tag", "sha": "c" * 40}}
        if "/commits/" in arguments[-1]:
            return commit
        return {"ref": "refs/tags/" + TAG}
    def run(arguments, **kwargs):
        calls.append((arguments, None))
        if arguments[:3] == ["gh", "release", "download"]:
            destination = Path(arguments[arguments.index("--dir") + 1])
            for path in bundle.iterdir():
                shutil.copy2(path, destination / path.name)
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(release, "gh_json", gh)
    monkeypatch.setattr(release.subprocess, "run", run)
    notes = bundle.parent / "notes.md"
    notes.write_text("Experimental prerelease\n")
    return calls, notes


def test_only_private_draft_is_created_and_downloaded_assets_are_verified(bundle, monkeypatch):
    calls, notes = draft_backend(monkeypatch, bundle)
    result = release.prepare_draft(REPO, bundle, notes, VERSION, TAG, SHA)
    assert result["isDraft"] and result["isPrerelease"]
    create = next(args for args, _ in calls if args[:3] == ["gh", "release", "create"])
    assert "--draft" in create and "--prerelease=true" in create and "--verify-tag" in create
    assert any(args[:3] == ["gh", "release", "download"] for args, _ in calls)
    payload = next(payload for _, payload in calls if payload is not None)
    assert payload == {"ref": "refs/tags/" + TAG, "sha": SHA}
    assert any("/git/ref/tags/" in args[-1] for args, _ in calls)
    assert not any("/commits/" in args[-1] for args, _ in calls)


def test_existing_annotated_tag_resolves_commit_without_recreating_ref(bundle, monkeypatch):
    calls, notes = draft_backend(monkeypatch, bundle, commit={"sha": SHA})
    release.prepare_draft(REPO, bundle, notes, VERSION, TAG, SHA)
    assert any("/commits/" in args[-1] for args, _ in calls)
    assert not any(payload is not None for _, payload in calls)


def test_absent_ref_is_recognized_from_real_api_status(monkeypatch):
    monkeypatch.setattr(release.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=1, stdout="", stderr="gh: Not Found (HTTP 404)"))
    assert release.gh_json(["api", f"repos/{REPO}/git/ref/tags/{TAG}"], missing=True) is None


def test_public_repository_is_refused_before_any_mutation(bundle, monkeypatch):
    calls, notes = draft_backend(monkeypatch, bundle, private=False)
    with pytest.raises(ValueError, match="private repository"):
        release.prepare_draft(REPO, bundle, notes, VERSION, TAG, SHA)
    assert len(calls) == 1


def test_published_release_is_never_modified(bundle, monkeypatch):
    calls, notes = draft_backend(monkeypatch, bundle, existing={"isDraft": False, "isPrerelease": True, "tagName": TAG})
    with pytest.raises(ValueError, match="published"):
        release.prepare_draft(REPO, bundle, notes, VERSION, TAG, SHA)
    assert not any(args[:3] == ["gh", "release", "upload"] for args, _ in calls)


def test_existing_tag_is_not_moved(bundle, monkeypatch):
    calls, notes = draft_backend(monkeypatch, bundle, commit={"sha": "b" * 40})
    with pytest.raises(ValueError, match="will not be moved"):
        release.prepare_draft(REPO, bundle, notes, VERSION, TAG, SHA)
    assert not any(payload is not None for _, payload in calls)


def test_github_permission_error_is_not_treated_as_missing_release(monkeypatch):
    monkeypatch.setattr(release.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=1, stdout="", stderr="gh: forbidden (HTTP 403)"))
    with pytest.raises(RuntimeError, match="403"):
        release.gh_json(["api", "repos/private/repo"], missing=True)
