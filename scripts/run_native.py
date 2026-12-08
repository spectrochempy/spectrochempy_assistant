"""Locate the current platform's artifact and wait for its smoke test to finish."""

import argparse
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full-profile", action="store_true")
    parser.add_argument("--gui-smoke-test", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if sys.platform == "win32":
        binary = root / "dist/SpectroChemPy-Assistant.exe"
    elif sys.platform == "darwin":
        binary = root / "dist/SpectroChemPy-Assistant.app/Contents/MacOS/SpectroChemPy-Assistant"
    else:
        artifacts = list((root / "dist").glob("SpectroChemPy-Assistant-linux-*.run"))
        if len(artifacts) != 1:
            raise RuntimeError("Expected exactly one native Linux artifact")
        binary = artifacts[0]
    if args.full_profile:
        command = [sys.executable, str(root / "scripts/smoke_install.py"), "--binary", str(binary)]
        timeout = 2400
    elif args.gui_smoke_test:
        command = [str(binary), "--gui-smoke-test"]
        timeout = 180
    else:
        parser.error("Choose --full-profile or --gui-smoke-test")
    subprocess.run(command, cwd=root, check=True, timeout=timeout)


if __name__ == "__main__":
    main()
