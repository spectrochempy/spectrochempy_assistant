"""Command-line entry point for the optional scientific MCP client."""

import argparse
import asyncio
import logging
import os
import sys
from dataclasses import replace
from pathlib import Path

from scpy_installer.connected_agent import GATEWAY_CHILD

from .config import MCP_STARTUP_TIMEOUT, WINDOWS, desktop_config, project_config
from .connection import DiagnosticError, doctor
from .policy import AgentFailure
from .providers import provider_endpoint


def connection_options(parser):
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--mcp-config", type=Path, help="Trusted Desktop JSON export for Other MCP client")
    source.add_argument("--project", type=Path, help="Independent Assistant project directory")
    parser.add_argument("--saved-only", action="store_true", help="Use the project’s saved context without JupyterLab")
    parser.add_argument("--project-launcher", type=Path, help="Absolute path to the project launcher")
    parser.add_argument("--study-id", help="Exact study ID")
    parser.add_argument("--mcp-startup-timeout", type=int, default=MCP_STARTUP_TIMEOUT,
                        help="Seconds to wait for the local MCP launcher to initialize (default: %(default)s)")
    parser.add_argument("--yes", action="store_true", help="Authorize the displayed local launcher without a prompt")


def inference_options(dialogue, *, gateway=False):
    providers = ("openai", "mistral", "ollama") if gateway else ("openai", "mistral")
    dialogue.add_argument("--provider", required=True, choices=providers)
    dialogue.add_argument("--model", required=True, help="Exact API model name")
    dialogue.add_argument("--allow-api", action="store_true", help="Allow a separate confirmation of API use")
    dialogue.add_argument("--notes", action="store_true", help="Include saved notes in the consent request")
    dialogue.add_argument("--live", action="store_true", help="Include live cell source in the consent request")
    dialogue.add_argument("--request-budget", type=int, default=16, help="Maximum API attempts for this session")
    dialogue.add_argument("--token-budget", type=int, default=64_000, help="Maximum reported tokens for this session")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="spectrochempy-agent", description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    diagnostic = actions.add_parser("doctor", help="Check a local Assistant MCP connection without an AI provider")
    dialogue = actions.add_parser("chat", help="Ask a provider about one study with read-only access")
    connection_options(diagnostic)
    connection_options(dialogue)
    inference_options(dialogue)
    gateway = actions.add_parser("mcp", help="Approve or serve a local scientific delegation Gateway")
    gateway_actions = gateway.add_subparsers(dest="gateway_action", required=True)
    for action, help_text in (("approve", "Approve a Gateway profile from a local terminal"),
                              ("serve", "Serve the approved Gateway over MCP stdio")):
        command = gateway_actions.add_parser(action, help=help_text)
        connection_options(command)
        inference_options(command, gateway=True)
        command.add_argument("--ollama-url", help="Local Ollama base URL (default: http://127.0.0.1:11434/v1)")
        command.add_argument("--ollama-auth", action="store_true", help="Use OLLAMA_API_KEY for the approved endpoint")
        command.add_argument("--consent-file", type=Path, required=True, help="Absolute path to the local approval file")
        command.add_argument("--timeout", type=int, default=210, help="Maximum seconds per scientific task")
        command.add_argument("--manual-fallback", action=argparse.BooleanOptionalAction, default=True,
                             help="Suggest manual Codex continuation after budget or provider errors")
    args = parser.parse_args(argv)
    command = {"chat": dialogue, "doctor": diagnostic, "mcp": gateway}[args.action]
    serving = args.action == "mcp" and args.gateway_action == "serve"
    if args.mcp_config is not None and (args.saved_only or args.project_launcher is not None):
        command.error("--saved-only and --project-launcher require --project")
    if args.study_id == "":
        command.error("--study-id must be nonempty")
    if not 1 <= args.mcp_startup_timeout <= 300:
        command.error("--mcp-startup-timeout must be from 1 to 300 seconds")
    if args.action in {"chat", "mcp"}:
        if not args.allow_api:
            command.error("this command requires --allow-api and a separate confirmation before API use")
        if not args.model.strip() or not args.model.isprintable() or len(args.model) > 160:
            command.error("provide a valid API model name")
        if args.request_budget < 1 or args.token_budget < 1:
            command.error("inference budgets must be positive")
        if args.saved_only and args.live:
            command.error("--live requires a running notebook connection")
    if args.action == "mcp":
        if args.provider != "ollama" and (args.ollama_url is not None or args.ollama_auth):
            command.error("--ollama-url and --ollama-auth require --provider ollama")
        try:
            provider_endpoint(args)
        except ValueError as error:
            command.error(str(error))
        if os.environ.get(GATEWAY_CHILD):
            command.error("a scientific Gateway cannot be used as the Assistant MCP launcher")
        if args.study_id is None or not args.consent_file.is_absolute() or not 1 <= args.timeout <= 900:
            command.error("provide an exact study ID, an absolute consent file and a timeout from 1 to 900 seconds")
        if not serving and not sys.stdin.isatty():
            command.error("approve the Gateway from a local interactive terminal")

    try:
        if args.mcp_config is not None:
            config = desktop_config(args.mcp_config)
        else:
            config = project_config(args.project, args.project_launcher, saved_only=args.saved_only)
        config = replace(config, startup_timeout=args.mcp_startup_timeout)
        if not serving:
            print(f"Local MCP launcher ({config.mode}):", file=sys.stderr)
            print(repr([str(config.command), *config.args]), file=sys.stderr)
            if config.mode == "desktop":
                notice = ("Open Assistant Desktop before running this command."
                          if WINDOWS or args.action != "doctor" else "Connecting may start Assistant Desktop.")
                print(notice, file=sys.stderr)
            if args.study_id is not None:
                print(f"Will check study ID {args.study_id!r}.", file=sys.stderr)
        if not serving and not args.yes:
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
                settings = {"PYDANTIC_AI_NO_VERSION_CHECK": "1", "PYDANTIC_AI_NO_BANNER": "1"}
                previous = {key: os.environ.get(key) for key in settings}
                os.environ.update(settings)
                try:
                    if args.action == "chat":
                        from .session import chat

                        asyncio.run(chat(config, args, read=input, echo=print))
                    else:
                        from .gateway import approve, build_gateway

                        if serving:
                            asyncio.run(build_gateway(config, args).run_stdio_async())
                        else:
                            asyncio.run(approve(config, args, read=input, echo=print))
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
