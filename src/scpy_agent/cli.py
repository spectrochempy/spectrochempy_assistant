"""Command-line entry point for the optional scientific MCP client."""

import argparse
import asyncio
import logging
import os
import sys
from pathlib import Path

from .config import WINDOWS, desktop_config, project_config
from .connection import DiagnosticError, doctor
from .policy import AgentFailure


def connection_options(parser):
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--mcp-config", type=Path, help="Trusted Desktop JSON export for Other MCP client")
    source.add_argument("--project", type=Path, help="Independent Assistant project directory")
    parser.add_argument("--saved-only", action="store_true", help="Use the project’s saved context without JupyterLab")
    parser.add_argument("--project-launcher", type=Path, help="Absolute path to the project launcher")
    parser.add_argument("--study-id", help="Exact study ID")
    parser.add_argument("--yes", action="store_true", help="Authorize the displayed local launcher without a prompt")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="spectrochempy-agent", description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    diagnostic = actions.add_parser("doctor", help="Check a local Assistant MCP connection without an AI provider")
    dialogue = actions.add_parser("chat", help="Ask a provider about one study with read-only access")
    connection_options(diagnostic)
    connection_options(dialogue)
    dialogue.add_argument("--provider", required=True, choices=("openai", "mistral"))
    dialogue.add_argument("--model", required=True, help="Exact API model name")
    dialogue.add_argument("--allow-api", action="store_true", help="Allow a separate confirmation of API use")
    dialogue.add_argument("--notes", action="store_true", help="Include saved notes in the consent request")
    dialogue.add_argument("--live", action="store_true", help="Include live cell source in the consent request")
    dialogue.add_argument("--request-budget", type=int, default=16, help="Maximum API attempts for this session")
    dialogue.add_argument("--token-budget", type=int, default=64_000, help="Maximum reported tokens for this session")
    args = parser.parse_args(argv)
    command = dialogue if args.action == "chat" else diagnostic
    if args.mcp_config is not None and (args.saved_only or args.project_launcher is not None):
        command.error("--saved-only and --project-launcher require --project")
    if args.study_id == "":
        command.error("--study-id must be nonempty")
    if args.action == "chat":
        if not args.allow_api:
            dialogue.error("chat requires --allow-api and a separate confirmation before API use")
        if not args.model.strip() or not args.model.isprintable() or len(args.model) > 160:
            dialogue.error("provide a valid API model name")
        if args.request_budget < 1 or args.token_budget < 1:
            dialogue.error("inference budgets must be positive")
        if args.saved_only and args.live:
            dialogue.error("--live requires a running notebook connection")

    try:
        if args.mcp_config is not None:
            config = desktop_config(args.mcp_config)
        else:
            config = project_config(args.project, args.project_launcher, saved_only=args.saved_only)
        print(f"Local MCP launcher ({config.mode}):", file=sys.stderr)
        print(repr([str(config.command), *config.args]), file=sys.stderr)
        if config.mode == "desktop":
            notice = ("Open Assistant Desktop before running this command."
                      if WINDOWS or args.action == "chat" else "Connecting may start Assistant Desktop.")
            print(notice, file=sys.stderr)
        if args.study_id is not None:
            print(f"Will check study ID {args.study_id!r}.", file=sys.stderr)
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
            if args.action == "doctor":
                for line in asyncio.run(doctor(config, args.study_id)):
                    print(line)
            else:
                from .session import chat

                settings = {"PYDANTIC_AI_NO_VERSION_CHECK": "1", "PYDANTIC_AI_NO_BANNER": "1"}
                previous = {key: os.environ.get(key) for key in settings}
                os.environ.update(settings)
                try:
                    asyncio.run(chat(config, args, read=input, echo=print))
                finally:
                    for key, value in previous.items():
                        if value is None:
                            os.environ.pop(key, None)
                        else:
                            os.environ[key] = value
        finally:
            logging.disable(log_threshold)
    except AgentFailure as error:
        print(f"Scientific session stopped ({error.code}): {error}", file=sys.stderr)
        if args.action == "chat":
            print("To continue manually, give Codex the study ID and your last question "
                  "in your regular Codex session.", file=sys.stderr)
        return 1
    except (DiagnosticError, ValueError) as error:
        print(f"MCP diagnostic failed: {error}", file=sys.stderr)
        return 1
    except ImportError:
        print("Install the optional client from the Assistant checkout with "
              "python -m pip install '.[agent]', or add [agent] to the local wheel path.", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("MCP command cancelled.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
