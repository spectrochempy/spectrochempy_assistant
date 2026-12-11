"""Build the independent, prebuilt JupyterLab extension wheel (no Node needed)."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scpy_installer.save_bridge import make_wheel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("dist/extension"))
    args = parser.parse_args()
    print(make_wheel(args.output, standalone=True))


if __name__ == "__main__":
    main()
