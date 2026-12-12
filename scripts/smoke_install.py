"""Exercise the command-line installer without touching an existing user workspace."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def run(command, **kwargs):
    subprocess.run([str(value) for value in command], check=True, timeout=1800, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, help="Optional headless CLI executable")
    args = parser.parse_args()
    command = [str(args.binary.resolve())] if args.binary else [sys.executable, "-m", "scpy_installer"]
    if args.binary and not args.binary.is_file():
        raise FileNotFoundError(args.binary)
    with tempfile.TemporaryDirectory(prefix="scp-assistant-smoke-") as temporary:
        scratch = Path(temporary)
        root = scratch / "Private scientific workspace"
        source = scratch / "Original measurements"
        source.mkdir()
        original = source / "measurement.txt"
        original.write_bytes(b"unique scientific input\n")
        run([*command, "--install", root, "--no-shortcut"])
        python = root / ("env/Scripts/python.exe" if os.name == "nt" else "env/bin/python")
        executed = json.loads((root / "checks/Welcome.executed.ipynb").read_text(encoding="utf-8"))
        code = [cell for cell in executed["cells"] if cell["cell_type"] == "code"]
        if not code or not all(cell.get("execution_count") is not None for cell in code):
            raise RuntimeError("Welcome notebook not fully executed")
        if any(output.get("output_type") == "error" for cell in code for output in cell.get("outputs", [])):
            raise RuntimeError("Welcome notebook contains an error")
        run([*command, "--new-study", root, "--study-title", "CI study", "--study-language", "fr", "--data-dir", source])
        run([python, "-c", "from pathlib import Path; import sys; from scpy_installer_save_bridge.assistant_service import StudyService; from scpy_installer_save_bridge.guide_service import GuideService; service=GuideService(StudyService(Path(sys.argv[1])/'workspace')); assert len(service.list()['guides']) == 24; result=service.adapt('general-import','studies/ci-study'); assert result['created']; print('Installed bridge and guides OK')", root])
        study = root / "workspace/studies/ci-study"
        expected = {name: (study / name).read_bytes() for name in (study.name + ".ipynb", study.name + "-study.md", "guides/general-import/guide.md")}
        run([*command, "--uninstall", root, "--yes"])
        if original.read_bytes() != b"unique scientific input\n":
            raise RuntimeError("External input changed")
        if any((study / name).read_bytes() != content for name, content in expected.items()):
            raise RuntimeError("Study changed during uninstall")
        print("Native install, fresh-kernel notebook, study, guides and data preservation OK")


if __name__ == "__main__":
    main()
