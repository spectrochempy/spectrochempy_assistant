"""Install a Desktop trial artifact on a disposable GitHub runner only."""

import argparse
import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

from macos_signing import verify_bundle


def nsis_command(artifact, destination):
    # NSIS consumes the entire unquoted remainder after the final /D=.
    prefix = subprocess.list2cmdline([str(artifact), "/S"])
    return f"{prefix} /D={destination}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    formats = parser.add_mutually_exclusive_group()
    formats.add_argument("--appimage", action="store_true")
    formats.add_argument("--rpm", action="store_true")
    args = parser.parse_args()
    if os.environ.get("GITHUB_ACTIONS") != "true":
        parser.error("This installation trial is restricted to disposable GitHub runners.")
    destination = args.destination.resolve()
    if destination.exists():
        parser.error("Choose a new trial destination.")
    suffix = ".exe" if sys.platform == "win32" else ".dmg" if sys.platform == "darwin" else ".deb"
    if args.appimage or args.rpm:
        if sys.platform != "linux":
            parser.error("AppImage and RPM require Linux")
        suffix = ".AppImage" if args.appimage else ".rpm"
    artifacts = list(args.artifacts.glob(f"*{suffix}"))
    if len(artifacts) != 1:
        parser.error("Expected one native Desktop installer.")
    artifact = artifacts[0].resolve()
    if args.appimage:
        destination.mkdir(parents=True)
        binary = destination / artifact.name
        shutil.copyfile(artifact, binary)
        binary.chmod(0o700)
    elif args.rpm:
        # Fedora tests the actual installation. Launch the same payload on the
        # Ubuntu builder without installing a foreign package on the host.
        destination.mkdir(parents=True)
        subprocess.run(["bsdtar", "-xf", str(artifact), "-C", str(destination)], check=True)
        binary, = destination.glob("opt/*/spectrochempy-assistant-desktop")
    elif sys.platform == "win32":
        subprocess.run(nsis_command(artifact, destination), shell=False, check=True)
        binary = destination / "spectrochempy-assistant-desktop.exe"
    elif sys.platform == "darwin":
        mounted = plistlib.loads(subprocess.check_output([
            "hdiutil", "attach", "-nobrowse", "-readonly", "-plist", str(artifact),
        ]))
        mount = next(Path(item["mount-point"]) for item in mounted["system-entities"] if "mount-point" in item)
        try:
            bundle = mount / "SpectroChemPy Assistant.app"
            shutil.copytree(bundle, destination / bundle.name, symlinks=True)
            verify_bundle(destination / bundle.name)
            binary = destination / bundle.name / "Contents/MacOS/SpectroChemPy Assistant"
        finally:
            subprocess.run(["hdiutil", "detach", str(mount)], check=True)
    else:
        subprocess.run(["sudo", "apt-get", "install", "-y", str(artifact)], check=True)
        installed = subprocess.check_output(["dpkg", "-L", "spectrochempy-assistant-desktop"], text=True)
        binary = next(Path(line) for line in installed.splitlines() if line.startswith("/opt/") and line.endswith("/spectrochempy-assistant-desktop"))
    if not binary.is_file():
        raise RuntimeError("Installed Desktop executable was not found.")
    with Path(os.environ["GITHUB_ENV"]).open("a", encoding="utf-8") as handle:
        handle.write(f"SCPY_PACKAGED_BINARY={binary}\n")
        handle.write(f"SCPY_PACKAGED_FIXTURE_PYTHON={sys.executable}\n")


if __name__ == "__main__":
    main()
