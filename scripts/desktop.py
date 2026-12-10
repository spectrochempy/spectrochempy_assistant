"""Prepare or run the local, pinned JupyterLab Desktop specialization."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

UPSTREAM = "https://github.com/jupyterlab/jupyterlab-desktop.git"
REVISION = "9107ff402a715a38eb82fc04e62a8802614b0b37"
ROOT = Path(__file__).resolve().parents[1]


def prepare(source):
    if not source.exists():
        source.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--no-checkout", UPSTREAM, str(source)], check=True)
        subprocess.run(["git", "-C", str(source), "checkout", "--detach", REVISION], check=True)
    revision = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    if revision != REVISION:
        raise ValueError("The upstream checkout does not match the pinned revision; it was left unchanged.")
    if subprocess.check_output(["git", "-C", str(source), "status", "--porcelain", "--untracked-files=no"], text=True).strip():
        raise ValueError("The upstream checkout has tracked changes; it was left unchanged.")
    npm = ["npm.cmd" if os.name == "nt" else "npm", "exec", "--yes", "--package", "node@24.15.0", "--package", "yarn@1.22.22", "--", "yarn"]
    subprocess.run([*npm, "install", "--frozen-lockfile", "--non-interactive"], cwd=source, check=True)
    if not (source / "node_modules/electron/path.txt").is_file():
        subprocess.run(["node", "node_modules/electron/install.js"], cwd=source, check=True)
    subprocess.run([*npm, "build"], cwd=source, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "start"))
    parser.add_argument("--upstream", type=Path, default=ROOT / ".local-state" / "desktop" / "upstream")
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--profile", type=Path, help="Separate disposable Electron profile for a trial")
    parser.add_argument("--no-sandbox", action="store_true", help="Testing only: explicitly disable Chromium's process sandbox")
    args = parser.parse_args()
    source = args.upstream.expanduser().resolve()
    if args.action == "prepare":
        prepare(source)
        return 0
    binary = source / "node_modules" / "electron" / "dist" / ("electron.exe" if os.name == "nt" else "Electron.app/Contents/MacOS/Electron" if sys.platform == "darwin" else "electron")
    if not binary.is_file() or not (source / "build/out/main/labview/labview.js").is_file():
        parser.error("Run the prepare command first.")
    revision = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    if revision != REVISION:
        parser.error("Unexpected upstream revision. Run prepare with a clean pinned checkout.")
    env = dict(os.environ, SCPY_JLD_SOURCE=str(source), SCPY_DESKTOP_PYTHON=sys.executable)
    env["PYTHONPATH"] = str(ROOT / "src")
    if args.workspace:
        env["SCPY_DESKTOP_WORKSPACE"] = str(args.workspace.expanduser().resolve())
    if args.profile:
        env["SCPY_DESKTOP_PROFILE"] = str(args.profile.expanduser().resolve())
    command = [str(binary)]
    if args.no_sandbox:
        print("Testing mode: Chromium's process sandbox is disabled. Use only a disposable workspace with trusted content.", file=sys.stderr)
        command.append("--no-sandbox")
    command.append(str(ROOT / "desktop"))
    result = subprocess.run(command, env=env, check=False)
    if sys.platform.startswith("linux") and not args.no_sandbox and result.returncode in {-5, -6, 133, 134}:
        print("If the error mentions chrome-sandbox, see docs/desktop.md. For a disposable prototype trial only, retry with: python scripts/desktop.py start --no-sandbox", file=sys.stderr)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
