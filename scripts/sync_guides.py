"""Copy the independently maintained local guide catalogue into installer assets."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    source = args.source.resolve()
    subprocess.run([sys.executable, str(source / "tools/validate_catalog.py")], check=True)
    destination = Path(__file__).resolve().parents[1] / "src/scpy_installer/assets/workflow_guides"
    destination.mkdir(exist_ok=True)
    for name in ("catalog.json", "COMMON.md", "INDEX.md", "README.md", "VALIDATION.json", "SOURCE_MANIFEST.json"):
        shutil.copy2(source / name, destination / name)
    shutil.copytree(source / "guides", destination / "guides", dirs_exist_ok=True)
    print(f"Guide snapshot copied to {destination}")


if __name__ == "__main__":
    main()
