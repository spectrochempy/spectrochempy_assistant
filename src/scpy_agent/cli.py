"""Command-line entry point for the optional scientific MCP client."""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from .config import WINDOWS, desktop_config, project_config
from .connection import DiagnosticError, doctor


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="spectrochempy-agent", description=__doc__)
    diagnostic = parser.add_subparsers(dest="action", required=True).add_parser(
        "doctor", help="Check a local Assistant MCP connection without an AI provider",
    )
    source = diagnostic.add_mutually_exclusive_group(required=True)
    source.add_argument("--mcp-config", type=Path, help="Trusted Desktop JSON export for Other MCP client")
    source.add_argument("--project", type=Path, help="Independent Assistant project directory")
    diagnostic.add_argument("--saved-only", action="store_true", help="Use the project’s saved context without JupyterLab")
    diagnostic.add_argument("--project-launcher", type=Path, help="Absolute path to the project launcher")
    diagnostic.add_argument("--study-id", help="Also check this exact study ID")
    diagnostic.add_argument("--yes", action="store_true", help="Authorize the displayed local launcher without a prompt")
    args = parser.parse_args(argv)
    if args.mcp_config is not None and (args.saved_only or args.project_launcher is not None):
        diagnostic.error("--saved-only and --project-launcher require --project")
    if args.study_id is not None and not 0 < len(args.study_id.strip()) <= 255:
        diagnostic.error("--study-id must contain between 1 and 255 characters")

    try:
        if args.mcp_config is not None:
            config = desktop_config(args.mcp_config)
        else:
            config = project_config(args.project, args.project_launcher, saved_only=args.saved_only)
        print(f"Local MCP launcher ({config.mode}):", file=sys.stderr)
        print(repr([str(config.command), *config.args]), file=sys.stderr)
        if config.mode == "desktop":
            notice = ("Open Assistant Desktop before running the diagnostic on Windows."
                      if WINDOWS else "Connecting may start Assistant Desktop.")
            print(notice, file=sys.stderr)
        study_id = args.study_id.strip() if args.study_id is not None else None
        if study_id is not None:
            print(f"Will check study ID {study_id!r}.", file=sys.stderr)
        if not args.yes:
            if not sys.stdin.isatty():
                raise ValueError("Review the trusted launcher above and pass --yes to run it without a terminal.")
            if input("Launch this local executable? [y/N] ").strip().lower() not in {"y", "yes"}:
                print("Cancelled. The MCP launcher was not started.", file=sys.stderr)
                return 1
        # The SDK can log raw frames and validation errors, including through the root logger.
        log_threshold = logging.getLogger().manager.disable
        logging.disable(logging.CRITICAL)
        try:
            lines = asyncio.run(doctor(config, study_id))
        finally:
            logging.disable(log_threshold)
        for line in lines:
            print(line)
    except (DiagnosticError, ValueError) as error:
        print(f"MCP diagnostic failed: {error}", file=sys.stderr)
        return 1
    except ImportError:
        print("Install the optional client from the Assistant checkout with "
              "python -m pip install '.[agent]', or add [agent] to the local wheel path.", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("MCP diagnostic cancelled.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
