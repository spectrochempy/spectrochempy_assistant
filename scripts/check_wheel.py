"""Check that a standalone wheel really carries the Assistant and its guides."""

import argparse
import json
import zipfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    wheels = list(args.directory.glob("spectrochempy_assistant-*.whl"))
    if len(wheels) != 1:
        raise RuntimeError(f"Expected one Assistant wheel, found {len(wheels)}")
    with zipfile.ZipFile(wheels[0]) as wheel:
        names = set(wheel.namelist())
        base = "scpy_installer/assets/"
        required = {
            "scpy_agent/cli.py", "scpy_agent/config.py", "scpy_agent/connection.py",
            "scpy_agent/backend.py", "scpy_agent/policy.py", "scpy_agent/providers.py", "scpy_agent/session.py",
            "scpy_agent/gateway.py",
            "scpy_installer/study_files.py", "scpy_installer/assistant_service.py",
            "scpy_installer/guide_service.py", "scpy_installer/active_context.py", "scpy_installer/mcp_connection.py", "scpy_installer/notebook_save.py", base + "profile.json",
            base + "save_bridge/__init__.py",
            base + "save_bridge/restart.html", base + "assistant-help.html", base + "assistant-whatsnew.html", base + "help-links.json",
            base + "save_bridge/labextension/package.json",
            base + "save_bridge/labextension/schemas/scpy-installer-save-bridge/plugin.json",
            base + "workflow_guides/catalog.json", base + "workflow_guides/COMMON.md",
        }
        if required - names:
            raise RuntimeError(f"Missing wheel files: {required - names}")
        guides = [name for name in names if name.startswith(base + "workflow_guides/guides/") and name.endswith(".md")]
        catalog = json.loads(wheel.read(base + "workflow_guides/catalog.json"))
        expected_guides = {base + "workflow_guides/" + guide["path"] for guide in catalog["guides"]}
        if set(guides) != expected_guides:
            raise RuntimeError(f"Wheel guides differ from catalogue: {set(guides) ^ expected_guides}")
        if not any(name.startswith(base + "save_bridge/labextension/static/") and name.endswith(".js") for name in names):
            raise RuntimeError("Prebuilt JupyterLab JavaScript missing")
        print(f"Wheel OK: {wheels[0].name}; {len(guides)} guides; catalogue {catalog['content_version']}")


if __name__ == "__main__":
    main()
