"""Package validated builds and prepare a private GitHub release draft only."""

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import tempfile
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "build-manifest.json"
SUMS = "SHA256SUMS"
PLATFORMS = {"linux", "windows", "macos"}


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def release_tag(version):
    match = re.fullmatch(r"(\d+\.\d+\.\d+)(?:(a|b|rc)(\d+))?", version)
    if not match:
        raise ValueError("Release versions must be X.Y.Z, X.Y.ZaN, X.Y.ZbN or X.Y.ZrcN")
    base, phase, number = match.groups()
    suffix = "" if not phase else "-" + {"a": "alpha", "b": "beta", "rc": "rc"}[phase] + "." + number
    return "v" + base + suffix


def source_info(tag=None):
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    expected = release_tag(version)
    if tag is not None and tag != expected:
        raise ValueError(f"Requested tag {tag!r} does not match package version {version!r} ({expected})")
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip():
        raise ValueError("Release sources must be a clean checkout")
    return version, expected, sha


def empty_directory(path):
    if path.is_symlink():
        raise ValueError("Output directories must not be symbolic links")
    if path.exists() and any(path.iterdir()):
        raise ValueError(f"Output directory is not empty: {path}")
    path.mkdir(parents=True, exist_ok=True)


def file_record(path):
    return {"name": path.name, "sha256": digest(path), "size": path.stat().st_size}


def archive_app(app, destination):
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in [app, *sorted(app.rglob("*"))]:
            name = path.relative_to(app.parent).as_posix()
            if path.is_symlink():
                if not path.resolve().is_relative_to(app.resolve()):
                    raise ValueError("The application bundle contains an external symbolic link")
                info = zipfile.ZipInfo(name)
                info.create_system = 3
                info.external_attr = (stat.S_IFLNK | 0o777) << 16
                archive.writestr(info, os.readlink(path).encode())
            else:
                archive.write(path, name)
    executable = app.name + "/Contents/MacOS/SpectroChemPy-Assistant"
    with zipfile.ZipFile(destination) as archive:
        if not (archive.getinfo(executable).external_attr >> 16) & 0o111:
            raise ValueError("Archived macOS application has no executable permission")
        if hashlib.sha256(archive.read(executable)).hexdigest() != digest(app / "Contents/MacOS/SpectroChemPy-Assistant"):
            raise ValueError("Archived macOS executable changed")


def package_build(dist, output, version, tag, sha, *, system=None, machine=None):
    system = system or platform.system()
    machine = machine or platform.machine()
    os_name = {"Linux": "linux", "Windows": "windows", "Darwin": "macos"}[system]
    architecture = {"AMD64": "x86_64", "x86_64": "x86_64", "aarch64": "arm64", "arm64": "arm64"}[machine]
    empty_directory(output)
    stem = f"SpectroChemPy-Assistant-{tag}-{os_name}-{architecture}"
    if system == "Darwin":
        artifact = output / (stem + ".zip")
        archive_app(dist / "SpectroChemPy-Assistant.app", artifact)
    else:
        filename = f"SpectroChemPy-Assistant-linux-{machine}.run" if system == "Linux" else "SpectroChemPy-Assistant.exe"
        artifact = output / (stem + (".run" if system == "Linux" else ".exe"))
        shutil.copy2(dist / filename, artifact)
    files = [file_record(artifact)]
    if system == "Linux":
        for suffix in ("-py3-none-any.whl", ".tar.gz"):
            path = dist / (f"spectrochempy_assistant-{version}" + suffix)
            shutil.copy2(path, output / path.name)
            files.append(file_record(output / path.name))
    record = {"schema": 1, "version": version, "tag": tag, "source_sha": sha,
              "platform": os_name, "architecture": architecture, "native": artifact.name, "files": files}
    (output / f"builder-{os_name}-{architecture}.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


def smoke_build(directory):
    reports = list(directory.glob("builder-*.json"))
    if len(reports) != 1:
        raise ValueError("Expected one native build report")
    report = json.loads(reports[0].read_text(encoding="utf-8"))
    artifact = directory / report["native"]
    if report["platform"] == "macos":
        with tempfile.TemporaryDirectory(prefix="scp-release-smoke-") as temporary:
            subprocess.run(["ditto", "-x", "-k", str(artifact.resolve()), temporary], check=True)
            program = Path(temporary) / "SpectroChemPy-Assistant.app/Contents/MacOS/SpectroChemPy-Assistant"
            subprocess.run([str(program), "--gui-smoke-test"], check=True, timeout=180)
    else:
        subprocess.run([str(artifact.resolve()), "--gui-smoke-test"], check=True, timeout=180)


def check_record(directory, record):
    name = record["name"]
    if not re.fullmatch(r"[A-Za-z0-9._+-]+", name):
        raise ValueError("Unsafe release asset name")
    path = directory / name
    if path.is_symlink() or not path.is_file() or file_record(path) != record:
        raise ValueError(f"Release asset failed integrity check: {name}")


def collect_builds(source, output, version, tag, sha):
    builders = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(source.glob("builder-*.json"))]
    if len(builders) != 3 or {item["platform"] for item in builders} != PLATFORMS:
        raise ValueError("A successful Linux, Windows and macOS build is required")
    files = []
    for builder in builders:
        if (builder["version"], builder["tag"], builder["source_sha"]) != (version, tag, sha):
            raise ValueError("Release builders used different versions or source commits")
        extension = {"linux": ".run", "windows": ".exe", "macos": ".zip"}[builder["platform"]]
        native = f"SpectroChemPy-Assistant-{tag}-{builder['platform']}-{builder['architecture']}" + extension
        expected = {native}
        if builder["platform"] == "linux":
            expected |= {f"spectrochempy_assistant-{version}-py3-none-any.whl", f"spectrochempy_assistant-{version}.tar.gz"}
        if builder["native"] != native or {item["name"] for item in builder["files"]} != expected:
            raise ValueError("Build report does not contain its expected release assets")
        for record in builder["files"]:
            check_record(source, record)
            files.append(record)
    if len(files) != 5 or len({item["name"] for item in files}) != 5:
        raise ValueError("Expected three native assets, one wheel and one source distribution")
    empty_directory(output)
    for record in files:
        shutil.copy2(source / record["name"], output / record["name"])
    manifest = {"schema": 1, "version": version, "tag": tag, "source_sha": sha, "builders": builders, "files": files}
    (output / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    paths = sorted([output / item["name"] for item in files] + [output / MANIFEST])
    (output / SUMS).write_text("".join(f"{digest(path)}  {path.name}\n" for path in paths), encoding="utf-8")
    verify_bundle(output, version, tag, sha)


def verify_bundle(directory, version, tag, sha):
    manifest = json.loads((directory / MANIFEST).read_text(encoding="utf-8"))
    if (manifest["version"], manifest["tag"], manifest["source_sha"]) != (version, tag, sha):
        raise ValueError("Release manifest does not describe the selected source")
    for record in manifest["files"]:
        check_record(directory, record)
    expected = {item["name"] for item in manifest["files"]} | {MANIFEST, SUMS}
    if {path.name for path in directory.iterdir()} != expected:
        raise ValueError("Unexpected or missing release files")
    paths = sorted([directory / name for name in expected - {SUMS}])
    sums = "".join(f"{digest(path)}  {path.name}\n" for path in paths)
    if (directory / SUMS).read_text(encoding="utf-8") != sums:
        raise ValueError("SHA256SUMS does not match the release assets")


def gh_json(arguments, *, missing=False, payload=None):
    command = ["gh", *arguments]
    if payload is not None:
        command.extend(["--input", "-"])
    result = subprocess.run(command, input=json.dumps(payload) if payload is not None else None,
                            text=True, capture_output=True, check=False)
    if result.returncode:
        if missing and ("HTTP 404" in result.stderr or "release not found" in result.stderr.lower()):
            return None
        raise RuntimeError(f"GitHub command failed: {result.stderr.strip()}")
    return json.loads(result.stdout)


def private_repository(repo):
    data = gh_json(["api", f"repos/{repo}"])
    if data["full_name"] != repo or not data["private"] or data["archived"]:
        raise ValueError("Draft releases require the selected active private repository")
    return data


def prepare_draft(repo, directory, notes, version, tag, sha):
    verify_bundle(directory, version, tag, sha)
    private_repository(repo)
    if not notes.is_file():
        raise ValueError("Release notes are required")
    view = ["release", "view", tag, "--repo", repo, "--json", "isDraft,isPrerelease,tagName,assets,url"]
    prerelease = "-" in tag
    existing = gh_json(view, missing=True)
    if existing is not None and (not existing["isDraft"] or existing["isPrerelease"] != prerelease or existing["tagName"] != tag):
        raise ValueError("Refusing to modify a published or non-prerelease release")
    names = {path.name for path in directory.iterdir()}
    if existing is not None and {item["name"] for item in existing["assets"]} - names:
        raise ValueError("The existing draft contains other assets; review it manually")
    reference = gh_json(["api", f"repos/{repo}/git/ref/tags/{tag}"], missing=True)
    if reference is not None:
        # Resolve annotated tags through the commits API only after proving the
        # ref exists; that API returns 422, rather than 404, for absent tags.
        target = gh_json(["api", f"repos/{repo}/commits/{tag}"])
        if target["sha"] != sha:
            raise ValueError("The existing tag points to another commit; it will not be moved")
    else:
        gh_json(["api", "--method", "POST", f"repos/{repo}/git/refs"], payload={"ref": "refs/tags/" + tag, "sha": sha})
    if existing is None:
        subprocess.run(["gh", "release", "create", tag, "--repo", repo, "--verify-tag", "--draft", f"--prerelease={str(prerelease).lower()}",
                        "--title", f"SpectroChemPy Assistant {tag}", "--notes-file", str(notes)], check=True)
    current = gh_json(view)
    if not current["isDraft"] or current["isPrerelease"] != prerelease:
        raise ValueError("Release is no longer a prerelease draft")
    subprocess.run(["gh", "release", "upload", tag, "--repo", repo, "--clobber", *[str(path) for path in sorted(directory.iterdir())]], check=True)
    with tempfile.TemporaryDirectory(prefix="scp-release-download-") as temporary:
        subprocess.run(["gh", "release", "download", tag, "--repo", repo, "--dir", temporary, "--pattern", "*"], check=True)
        downloaded = Path(temporary)
        verify_bundle(downloaded, version, tag, sha)
        if any(digest(downloaded / name) != digest(directory / name) for name in names):
            raise ValueError("Downloaded release assets differ from validated local assets")
    final = gh_json(view)
    if not final["isDraft"] or final["isPrerelease"] != prerelease:
        raise ValueError("Release changed state during verification")
    private_repository(repo)
    print(final["url"])
    return final


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("validate", "package", "smoke", "collect", "draft"))
    parser.add_argument("--tag")
    parser.add_argument("--source-sha")
    parser.add_argument("--dist", type=Path, default=Path("dist"))
    parser.add_argument("--input", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--repo")
    args = parser.parse_args()
    if args.command in {"smoke", "collect", "draft"} and args.input is None:
        parser.error("--input is required")
    if args.command in {"package", "collect"} and args.output is None:
        parser.error("--output is required")
    if args.command == "draft" and args.repo is None:
        parser.error("--repo is required")
    version, tag, sha = source_info(args.tag)
    if args.source_sha and args.source_sha != sha:
        raise ValueError("Checked-out commit differs from the requested source SHA")
    if args.command == "validate":
        if args.repo:
            data = private_repository(args.repo)
            if os.environ.get("GITHUB_REF", "refs/heads/" + data["default_branch"]) != "refs/heads/" + data["default_branch"]:
                raise ValueError("Release preparation must run from the default branch")
        print(json.dumps({"version": version, "tag": tag, "source_sha": sha}))
    elif args.command == "package":
        if args.output is None:
            parser.error("--output is required")
        package_build(args.dist, args.output, version, tag, sha)
    elif args.command == "smoke":
        smoke_build(args.input)
    elif args.command == "collect":
        collect_builds(args.input, args.output, version, tag, sha)
    else:
        prepare_draft(args.repo, args.input, ROOT / "docs/releases" / (tag + ".md"), version, tag, sha)


if __name__ == "__main__":
    main()
