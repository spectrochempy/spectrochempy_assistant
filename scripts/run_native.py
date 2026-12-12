"""Run the opt-in scientific profile check with the headless Python CLI."""

import argparse
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full-profile", action="store_true", required=True)
    parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable, str(root / "scripts/smoke_install.py")], cwd=root, check=True, timeout=2400)


if __name__ == "__main__":
    main()
