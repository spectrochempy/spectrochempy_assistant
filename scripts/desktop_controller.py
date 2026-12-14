"""Console-protocol controller bundled privately with the Desktop application."""

import importlib.util
import json
import subprocess
import sys

from scpy_installer import core, desktop_backend


def main():
    if sys.argv[1:] == ["--self-check"]:
        from mcp.server.fastmcp import FastMCP

        from scpy_installer.https import https_context

        https_context()  # Load trust roots from the packaged controller offline.
        # Check bundled assets and binaries without opening a workspace or window.
        assert FastMCP("Controller self-check") is not None
        assert core.uv_binary().is_file()
        assert (core.ASSETS / "profile.json").is_file()
        assert core.ASSETS.with_name("launcher.py").is_file()
        if getattr(sys, "frozen", False) and importlib.util.find_spec("tkinter") is not None:
            raise RuntimeError("The Desktop controller must not bundle tkinter.")
        version = subprocess.check_output([str(core.uv_binary()), "--version"], env=core.clean_environment(), text=True).strip()
        print(json.dumps({"ok": True, "frozen": bool(getattr(sys, "frozen", False)), "interface": "electron", "tk_bundled": False, "uv": version}))
        return 0
    return desktop_backend.main()


if __name__ == "__main__":
    raise SystemExit(main())
