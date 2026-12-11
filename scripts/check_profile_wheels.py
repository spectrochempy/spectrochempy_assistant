"""Resolve shipped runtime profiles using wheels only for a target platform.

This checks published dependency availability; it does not execute target wheels
or qualify native application startup, Rosetta or scientific notebook results.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scpy_installer.core import ASSETS, RUNTIME_INSTALL_OPTIONS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", required=True, help="uv target triple, e.g. x86_64-apple-darwin")
    parser.add_argument("--uv", default="uv")
    parser.add_argument("--macos-version", help="Minimum macOS version used for wheel selection")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    profile = json.loads((ASSETS / "profile.json").read_text(encoding="utf-8"))
    env = dict(os.environ)
    if args.macos_version:
        if not args.platform.endswith("-apple-darwin"):
            parser.error("--macos-version requires a macOS platform")
        if not all(part.isdigit() for part in args.macos_version.split(".")):
            parser.error("Use a numeric macOS version, e.g. 13.0")
        env["MACOSX_DEPLOYMENT_TARGET"] = args.macos_version
    target = args.platform + (f"-macos{args.macos_version}" if args.macos_version else "")
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="scp-profile-wheels-") as temporary:
        for name, requirements in (("base", profile["base"]), ("ai", profile["base"] + profile["ai"])):
            source = Path(temporary) / f"{name}.in"
            source.write_text("\n".join(requirements) + "\n", encoding="utf-8")
            destination = args.output / f"{target}-{name}.txt"
            subprocess.run([
                args.uv, "--no-config", "--no-cache", "pip", "compile", str(source),
                *RUNTIME_INSTALL_OPTIONS, "--python-platform", args.platform,
                "--python-version", profile["python"], "--output-file", str(destination),
                "--quiet",
            ], check=True, env=env)
            print(f"Wheel-only resolution OK: {target}, Python {profile['python']}, {name}")


if __name__ == "__main__":
    main()
