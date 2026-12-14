"""Install the distribution in a clean venv and exercise it outside the checkout."""

import argparse
import os
import subprocess
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path)
    parser.add_argument("venv", type=Path)
    args = parser.parse_args()
    wheels = list(args.dist.glob("spectrochempy_assistant-*.whl"))
    if len(wheels) != 1:
        raise RuntimeError("Expected one Assistant wheel")
    scripts = args.venv.resolve() / ("Scripts" if os.name == "nt" else "bin")
    python = scripts / ("python.exe" if os.name == "nt" else "python")
    subprocess.run([str(python), "-m", "pip", "install", "--force-reinstall", "--no-deps", str(wheels[0].resolve())], check=True)
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    with tempfile.TemporaryDirectory(prefix="scp-wheel-check-") as folder:
        for name in ("spectrochempy-assistant", "spectrochempy-setup", "spectrochempy-agent"):
            command = scripts / (name + (".exe" if os.name == "nt" else ""))
            subprocess.run([str(command), "--help"], cwd=folder, env=env, check=True, timeout=30, stdout=subprocess.DEVNULL)
        subprocess.run([str(python), "-c", "from scpy_installer.save_bridge import make_wheel; from pathlib import Path; p=make_wheel(Path('.')); assert p.is_file(); print('Standalone bridge wheel OK')"], cwd=folder, env=env, check=True)


if __name__ == "__main__":
    main()
