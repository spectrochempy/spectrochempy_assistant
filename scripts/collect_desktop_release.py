"""Collect the validated Desktop installers for a release or prerelease."""

import argparse
import json
import shutil
import subprocess
import tomllib
from pathlib import Path

from release_manifest import MANIFEST, SUMS, empty_directory, file_record

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {
    "desktop-preview-Linux-X64": ("linux_amd64.deb", "linux", {"x86_64"}),
    "desktop-preview-Linux-X64-AppImage": ("linux_x64.AppImage", "linux", {"x86_64"}),
    "desktop-preview-Linux-X64-RPM": ("linux_x86_64.rpm", "linux", {"x86_64"}),
    "desktop-preview-Linux-ARM64": ("linux_arm64.deb", "linux", {"arm64", "aarch64"}),
    "desktop-preview-Windows-ARM64": ("win_arm64.exe", "win32", {"arm64", "aarch64"}),
    "desktop-preview-Windows-X64": ("win_x64.exe", "win32", {"amd64", "x86_64"}),
    "desktop-preview-macOS-ARM64": ("mac_arm64.dmg", "darwin", {"arm64"}),
    "desktop-preview-macOS-X64": ("mac_x64.dmg", "darwin", {"x86_64"}),
}
SMOKE_EXPECTED = {
    "packaged": True,
    "controllerFrozen": True,
    "logoLoaded": True,
    "sourceEnvironmentRemoved": True,
    "sandboxDisabledForTest": False,
    "fixtureStudyCreated": True,
    "notebookExecutions": 0,
    "modelMessages": 0,
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def collect(input_dir, output, source_sha, *, include_lab_wheel=False):
    version = read_json(ROOT / "desktop" / "package.json")["version"]
    lab_version = None
    if include_lab_wheel:
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip()
        if head != source_sha or dirty:
            raise ValueError("The extension wheel requires a clean checkout of the exact release commit")
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        lab_version = project["project"]["version"]
        expected = version.replace("-alpha.", "a").replace("-beta.", "b").replace("-rc.", "rc")
        if lab_version != expected:
            raise ValueError("Desktop and extension release versions differ")
    if {path.name for path in input_dir.iterdir()} != TARGETS.keys():
        raise ValueError("Expected exactly the configured native Desktop build artifacts")

    installers, records = [], []
    provenance = None
    for artifact, (suffix, platform, architectures) in TARGETS.items():
        folder = input_dir / artifact
        build = read_json(folder / "desktop-artifacts" / "desktop-build.json")
        smoke = read_json(folder / "desktop-results" / "result.json")
        if (
            build["version"] != version
            or build["platform"] != platform
            or build["architecture"].lower() not in architectures
            or build["source_commit"] != source_sha
            or build["source_dirty"] is not False
        ):
            raise ValueError(f"{artifact}: unexpected Desktop build source or target")
        if platform == "darwin":
            signing = build.get("macos_signing") or {}
            if (
                build.get("signed") is not True
                or build.get("publisher_signed") is not False
                or build.get("notarized") is not False
                or signing.get("mode") != "ad-hoc"
                or signing.get("verified") is not True
                or type(signing.get("native_files")) is not int
                or signing["native_files"] < 1
            ):
                raise ValueError(f"{artifact}: Desktop ad-hoc seal was not verified")
        toolchain = {key: build[key] for key in ("upstream", "electron", "builder")}
        if provenance is None:
            provenance = toolchain
        if toolchain != provenance:
            raise ValueError(f"{artifact}: Desktop build toolchain differs between targets")
        expected_arch = "arm64" if "arm64" in architectures else "x64"
        if smoke.get("arch") != expected_arch:
            raise ValueError(f"{artifact}: unexpected Electron architecture")
        if platform == "linux" and smoke.get("linuxPackage") != Path(suffix).suffix[1:]:
            raise ValueError(f"{artifact}: unexpected application format in smoke test")
        if smoke["platform"] != platform or any(
            smoke[key] != value for key, value in SMOKE_EXPECTED.items()
        ):
            raise ValueError(f"{artifact}: installed application smoke did not qualify")

        installer = folder / "desktop-artifacts" / f"spectrochempy_assistant_{version}_{suffix}"
        record = file_record(installer)
        checksum = f"{record['sha256']}  {installer.name}"
        sidecar = installer.with_suffix(installer.suffix + ".sha256")
        if sidecar.read_text(encoding="utf-8").strip() != checksum:
            raise ValueError(f"{artifact}: installer digest differs from the native build")
        installers.append(installer)
        records.append({**record, "build": build, "smoke": smoke})

    empty_directory(output)
    for installer in installers:
        shutil.copyfile(installer, output / installer.name)
    manifest = {
        "tag": f"spectrochempy_assistant-v{version}",
        "version": version,
        "source_commit": source_sha,
        "assets": records,
    }
    checksums = list(records)
    if include_lab_wheel:
        from scpy_installer.save_bridge import make_wheel
        wheel = make_wheel(output, standalone=True, release_version=lab_version)
        manifest["extension"] = file_record(wheel)
        checksums.append(manifest["extension"])
    manifest_path = output / MANIFEST
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    checksums.append(file_record(manifest_path))
    (output / SUMS).write_text(
        "".join(f"{record['sha256']}  {record['name']}\n" for record in checksums),
        encoding="utf-8",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--include-lab-wheel", action="store_true")
    args = parser.parse_args()
    collect(args.input, args.output, args.source_sha, include_lab_wheel=args.include_lab_wheel)


if __name__ == "__main__":
    main()
