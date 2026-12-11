"""Rebuild the bundled frontend; Node/npm are only needed by developers."""

import shutil
import subprocess
import sys
from pathlib import Path

import jupyterlab


def main():
    root = Path(__file__).resolve().parents[1]
    frontend = root / "bridge-frontend"
    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError("Node.js and npm are required to rebuild the frontend")
    subprocess.run([npm, "ci", "--no-audit", "--no-fund"], cwd=frontend, check=True)
    builder = frontend / "node_modules" / "@jupyterlab" / "builder" / "lib" / "build-labextension.js"
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Node.js is required to rebuild the frontend")
    subprocess.run([node, str(root / "scripts" / "build_user_help.mjs")], check=True)
    subprocess.run([
        node, str(builder), str(frontend), "--core-path",
        str(Path(jupyterlab.__file__).parent / "staging"),
    ], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
