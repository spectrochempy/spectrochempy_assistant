"""Console-protocol controller bundled privately with the Desktop application."""

import json
import subprocess
import sys

from scpy_installer import core, desktop_backend


def main():
    if sys.argv[1:] == ["--self-check"]:
        import tkinter
        from mcp.server.fastmcp import FastMCP

        # Check bundled assets and binaries without opening a workspace or window.
        assert FastMCP("Controller self-check") is not None
        assert core.uv_binary().is_file()
        assert (core.ASSETS / "profile.json").is_file()
        assert core.ASSETS.with_name("launcher.py").is_file()
        version = subprocess.check_output([str(core.uv_binary()), "--version"], env=core.clean_environment(), text=True).strip()
        print(json.dumps({"ok": True, "frozen": bool(getattr(sys, "frozen", False)), "tk": tkinter.TkVersion, "uv": version}))
        return 0
    return desktop_backend.main()


if __name__ == "__main__":
    raise SystemExit(main())
