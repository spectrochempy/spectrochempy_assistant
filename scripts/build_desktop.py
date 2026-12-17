"""Build the specialized Desktop installer natively, with its private controller."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from desktop import REVISION
from desktop_licenses import collect_licenses
from macos_signing import verify_bundle

ROOT = Path(__file__).resolve().parents[1]


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def build_controller(work):
    """Freeze and verify the headless controller without requiring an Electron build."""
    work = Path(work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    package = ROOT / "src/scpy_installer"
    uv = shutil.which("uv")
    if not uv:
        raise RuntimeError("Install the Python build profile, including uv, first.")
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir",
        "--exclude-module", "tkinter", "--exclude-module", "_tkinter",
        "--console", "--name", "SCPY-Desktop-Controller", "--paths", str(ROOT / "src"),
        "--distpath", str(work / "python"), "--workpath", str(work / "pyinstaller"),
        "--specpath", str(work), "--copy-metadata", "mcp",
        "--collect-data", "rfc3987_syntax",
        "--add-binary", f"{uv}{os.pathsep}bin",
        "--add-data", f"{package}{os.pathsep}scpy_installer",
        str(ROOT / "scripts/desktop_controller.py"),
    ], cwd=ROOT, check=True)
    controller = work / "python/SCPY-Desktop-Controller"
    binary = controller / ("SCPY-Desktop-Controller.exe" if os.name == "nt" else "SCPY-Desktop-Controller")
    subprocess.run([str(binary), "--self-check"], check=True)
    return controller


def build(upstream, work, output, directory=False, *, appimage=False, rpm=False):
    upstream, work, output = (p.expanduser().resolve() for p in (upstream, work, output))
    revision = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    if revision != REVISION or subprocess.check_output(
        ["git", "-C", str(upstream), "status", "--porcelain", "--untracked-files=no"], text=True
    ).strip():
        raise ValueError("Build from a clean, prepared, pinned JupyterLab Desktop checkout.")
    electron = json.loads((upstream / "node_modules/electron/package.json").read_text(encoding="utf-8"))["version"]
    builder = json.loads((upstream / "node_modules/electron-builder/package.json").read_text(encoding="utf-8"))["version"]
    if electron != "42.5.0" or builder != "26.15.7":
        raise ValueError("Unexpected Electron or builder version; run scripts/desktop.py prepare.")
    if not (upstream / "build/out/main/labview/preload.js").is_file():
        raise ValueError("Run scripts/desktop.py prepare first.")
    if work.exists() and any(work.iterdir()):
        raise ValueError("Choose a new or empty disposable build folder; nothing was removed.")
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    stage = work / "app"
    stage.mkdir()
    for path in (ROOT / "desktop").iterdir():
        if path.suffix in {".js", ".cjs", ".html", ".css"} and not (
            path.name.endswith(".test.cjs") or "smoke" in path.name
        ):
            shutil.copy2(path, stage / path.name)
    shutil.copytree(ROOT / "editor-adapters/jupyterlab", stage / "editor-adapters/jupyterlab")
    shutil.copy2(ROOT / "src/scpy_installer/assets/assistant-help.html", stage / "assistant-help.html")
    shutil.copy2(ROOT / "src/scpy_installer/assets/assistant-whatsnew.html", stage / "assistant-whatsnew.html")
    shutil.copy2(ROOT / "src/scpy_installer/assets/help-links.json", stage / "help-links.json")
    home = stage / "home.html"
    home.write_text(home.read_text(encoding="utf-8").replace(
        "../src/scpy_installer/assets/scpy.png", "icon.png"
    ), encoding="utf-8")
    collect_licenses(ROOT, upstream, stage / "licenses")
    upstream_stage = stage / "upstream"
    upstream_stage.mkdir()
    shutil.copytree(upstream / "build", upstream_stage / "build")
    shutil.copy2(upstream / "LICENSE", upstream_stage / "LICENSE")
    shutil.copy2(ROOT / "LICENSE", stage / "LICENSE")
    metadata = json.loads((ROOT / "desktop/package.json").read_text(encoding="utf-8"))
    linux_format = "AppImage" if appimage else "rpm" if rpm else "deb"
    if sys.platform == "linux":
        metadata["linuxPackage"] = linux_format
    metadata["dependencies"] = json.loads((upstream / "package.json").read_text(encoding="utf-8"))["dependencies"]
    write_json(stage / "package.json", metadata)
    shutil.copy2(upstream / "yarn.lock", stage / "yarn.lock")
    subprocess.run([
        "npm.cmd" if os.name == "nt" else "npm", "exec", "--yes", "--package", "node@24.15.0",
        "--package", "yarn@1.22.22", "--", "yarn", "install", "--production",
        "--frozen-lockfile", "--non-interactive", "--ignore-scripts",
    ], cwd=stage, check=True)

    # Convert the existing logo to native icon containers; no new branding.
    from PIL import Image

    icons = work / "icons"
    icons.mkdir()
    logo = Image.open(ROOT / "src/scpy_installer/assets/scpy.png").convert("RGBA")
    logo = logo.resize((1024, 1024), Image.Resampling.LANCZOS)
    logo.save(icons / "icon.png")
    logo.save(icons / "icon.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
    logo.save(icons / "icon.icns")
    linux_icons = icons / "linux"
    linux_icons.mkdir()
    for size in (16, 24, 32, 48, 64, 128, 256, 512, 1024):
        logo.resize((size, size), Image.Resampling.LANCZOS).save(linux_icons / f"{size}x{size}.png")
    shutil.copy2(icons / "icon.png", stage / "icon.png")

    controller = build_controller(work)
    config = {
        "appId": "org.spectrochempy.assistant.desktop",
        "productName": "SpectroChemPy Assistant",
        "executableName": "SpectroChemPy Assistant" if sys.platform == "darwin" else "spectrochempy-assistant-desktop",
        "artifactName": "spectrochempy_assistant_${version}_${os}_${arch}.${ext}",
        "electronVersion": electron,
        "electronDist": str(upstream / "node_modules/electron/dist"),
        "asar": False,
        "npmRebuild": False,
        "directories": {"output": str(output), "buildResources": str(icons)},
        "files": ["**/*", "!yarn.lock"],
        "extraResources": [{"from": str(controller), "to": "controller"}],
        "linux": {"target": [linux_format], "category": "Science", "syncDesktopName": True,
                  "icon": str(linux_icons),
                  "maintainer": "SpectroChemPy developers", "desktop": {"entry": {"StartupWMClass": "spectrochempy-assistant-desktop"}}},
        # Append ALSA without replacing electron-builder's default dependencies.
        "deb": {"fpm": ["--depends", "libasound2t64 | libasound2"]},
        "rpm": {"artifactName": "spectrochempy_assistant_${version}_linux_x86_64.rpm",
                "fpm": ["--depends", "alsa-lib"]},
        # Override electron-builder's legacy AppImage --no-sandbox default.
        "appImage": {"executableArgs": [], "artifactName": "spectrochempy_assistant_${version}_linux_x64.AppImage"},
        "win": {"target": ["nsis"], "icon": str(icons / "icon.ico")},
        "nsis": {"oneClick": False, "perMachine": False, "allowToChangeInstallationDirectory": True,
                 "createDesktopShortcut": True, "createStartMenuShortcut": True,
                 "deleteAppDataOnUninstall": False},
        "mac": {"target": ["dmg"], "icon": str(icons / "icon.icns"),
                "category": "public.app-category.education", "identity": "-",
                "hardenedRuntime": True, "strictVerify": True, "notarize": False},
        "dmg": {"sign": False},
    }
    if sys.platform == "linux" and linux_format == "deb" and not directory:
        metainfo = ROOT / "desktop" / (config["appId"] + ".metainfo.xml")
        config["deb"]["fpm"].append(f"{metainfo}=/usr/share/metainfo/{metainfo.name}")
    config_path = work / "electron-builder.json"
    write_json(config_path, config)
    command = ["node", str(upstream / "node_modules/electron-builder/cli.js"),
               "--projectDir", str(stage), "--config", str(config_path), "--publish", "never"]
    if directory:
        command.append("--dir")
    subprocess.run(command, check=True)
    macos_signing = None
    if sys.platform == "darwin":
        bundles = list((output / "mac").glob("*.app")) + list((output / "mac-arm64").glob("*.app"))
        if len(bundles) != 1:
            raise RuntimeError("Expected exactly one native Desktop .app to verify.")
        macos_signing = verify_bundle(bundles[0])
    for path in output.iterdir():
        if path.suffix.lower() in {".rpm", ".appimage", ".deb", ".exe", ".dmg"} and path.is_file():
            with path.open("rb") as handle:
                digest = hashlib.file_digest(handle, "sha256").hexdigest()
            path.with_suffix(path.suffix + ".sha256").write_text(f"{digest}  {path.name}\n")
    write_json(output / "desktop-build.json", {
        "version": metadata["version"], "upstream": REVISION, "electron": electron,
        "builder": builder, "platform": sys.platform, "architecture": platform.machine(),
        "python": platform.python_version(), "signed": macos_signing is not None,
        "publisher_signed": False, "notarized": False, "macos_signing": macos_signing,
        "source_commit": subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
        "source_dirty": bool(subprocess.check_output(["git", "-C", str(ROOT), "status", "--porcelain"], text=True).strip()),
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dir", action="store_true", help="Build an unpacked application only")
    formats = parser.add_mutually_exclusive_group()
    formats.add_argument("--rpm", action="store_true", help="Build a Linux x64 RPM")
    formats.add_argument("--appimage", action="store_true", help="Build a portable Linux x64 image")
    args = parser.parse_args()
    if (args.appimage or args.rpm) and (args.dir or sys.platform != "linux" or platform.machine() != "x86_64"):
        parser.error("--appimage and --rpm require a packaged Linux x64 build")
    build(args.upstream, args.work_dir, args.output, args.dir, appimage=args.appimage, rpm=args.rpm)


if __name__ == "__main__":
    main()
