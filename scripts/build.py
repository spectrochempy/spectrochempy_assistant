"""Build the native installer on Linux, Windows or macOS with the same sources."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("dist"))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    package = root / "src" / "scpy_installer"
    uv = shutil.which("uv")
    if not uv:
        raise RuntimeError("Installer uv dans l’environnement de construction")
    args.work_dir.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile",
        "--windowed", "--name", "SpectroChemPy-Assistant", "--paths", str(root / "src"),
        "--distpath", str(args.output.resolve()),
        "--workpath", str((args.work_dir / "pyinstaller").resolve()),
        "--specpath", str(args.work_dir.resolve()),
        "--add-binary", f"{uv}{os.pathsep}bin",
        "--add-data", f"{package / 'assets'}{os.pathsep}scpy_installer/assets",
        "--add-data", f"{package / 'study_files.py'}{os.pathsep}scpy_installer",
        "--add-data", f"{package / 'assistant_service.py'}{os.pathsep}scpy_installer",
        "--add-data", f"{package / 'guide_service.py'}{os.pathsep}scpy_installer",
        "--add-data", f"{package / 'launcher.py'}{os.pathsep}scpy_installer",
        "--add-data", f"{package / 'mcp_connection.py'}{os.pathsep}scpy_installer",
        "--add-data", f"{package / 'mcp_persona_manager.py'}{os.pathsep}scpy_installer",
        "--add-data", f"{package / 'active_context.py'}{os.pathsep}scpy_installer",
        "--add-data", f"{package / 'validation.py'}{os.pathsep}scpy_installer",
        str(root / "scripts" / "entrypoint.py"),
    ]
    if sys.platform in {"win32", "darwin"}:
        command.extend(["--icon", str(package / "assets/scpy.png")])
    if sys.platform == "darwin":
        command.extend(["--osx-bundle-identifier", "org.spectrochempy.assistant"])
    subprocess.run(command, cwd=root, check=True)
    if sys.platform.startswith("linux"):
        built = args.output / "SpectroChemPy-Assistant"
        artifact = args.output / f"SpectroChemPy-Assistant-linux-{platform.machine()}.run"
        built.replace(artifact)
    elif sys.platform == "win32":
        artifact = args.output / "SpectroChemPy-Assistant.exe"
    else:
        artifact = args.output / "SpectroChemPy-Assistant.app"
    if artifact.is_file():
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        artifact.with_suffix(artifact.suffix + ".sha256").write_text(
            f"{digest}  {artifact.name}\n", encoding="utf-8"
        )
    versions = subprocess.run(
        [sys.executable, "-m", "pip", "freeze"], check=True, capture_output=True, text=True
    ).stdout
    (args.output / "build-environment.txt").write_text(versions, encoding="utf-8")
    (args.output / "build-platform.json").write_text(
        json.dumps({"platform": platform.platform(), "python": sys.version}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Installateur : {artifact.resolve()}")


if __name__ == "__main__":
    main()
