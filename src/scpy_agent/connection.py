"""Connect to the existing Assistant over MCP stdio."""

import asyncio
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path

from scpy_installer.connected_agent import GATEWAY_CHILD

from .config import WINDOWS, ConnectionConfig

INIT_TIMEOUT = 15
CALL_TIMEOUT = 30
CONNECT_TIMEOUT = 120
DESKTOP_SESSION_ENV = (
    "DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "XDG_SESSION_TYPE", "DBUS_SESSION_BUS_ADDRESS",
)


class DiagnosticError(RuntimeError):
    """An actionable diagnostic safe to show in the terminal."""


async def discard_message(_message):
    """Server notifications can contain private values."""


async def discard_progress(_progress, _total, _message):
    """Keep the terminal output independent of MCP notification content."""


@asynccontextmanager
async def connect(config: ConnectionConfig, *, gateway_child=False):
    from fastmcp.client.transports import StdioTransport
    from pydantic_ai.mcp import MCPToolset

    if WINDOWS:
        from mcp.os.win32.utilities import get_windows_executable_command

        # MCP can substitute PATHEXT siblings even for an absolute .exe argument.
        resolved = get_windows_executable_command(str(config.command))
        if Path(resolved) != config.command:
            raise DiagnosticError("The Windows MCP launcher resolves to a different file. "
                                  "Check the chosen executable and PATHEXT.")

    # The MCP SDK already supplies a short list of platform defaults.
    allowed = ("TMPDIR", "TMP", "TEMP", "LANG", "LC_ALL")
    if config.mode == "desktop":
        allowed += DESKTOP_SESSION_ENV
    env = {key: os.environ[key] for key in allowed if key in os.environ}
    search_path = [directory for directory in os.get_exec_path() if Path(directory).is_absolute()]
    env["PATH"] = os.pathsep.join(search_path or [str(config.command.parent)])
    env["PYTHONUTF8"] = "1"
    if gateway_child:
        env[GATEWAY_CHILD] = "1"
    if config.reset_pyinstaller:
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    transport = StdioTransport(
        command=str(config.command), args=list(config.args), env=env,
        cwd=str(config.command.parent), keep_alive=False, log_file=Path(os.devnull),
    )
    try:
        async with MCPToolset(
            transport,
            init_timeout=INIT_TIMEOUT,
            read_timeout=CONNECT_TIMEOUT,
            prefer_tasks=False,
            tool_error_behavior="error",
            log_handler=discard_message,
            progress_handler=discard_progress,
        ) as tools:
            yield tools
    finally:
        await transport.close()


async def doctor(config: ConnectionConfig, study_id: str | None) -> list[str]:
    """Check local authorization and optionally verify one exact study ID."""
    try:
        from anyio import BrokenResourceError, ClosedResourceError, EndOfStream
        from fastmcp.exceptions import ClientError, FastMCPError
        from mcp import McpError
    except (OSError, ValueError, RuntimeError):
        raise DiagnosticError("Could not initialize the MCP client. Check its environment settings.") from None

    stage = "start the MCP server. Check the launcher and its installed MCP dependencies"
    try:
        async with connect(config) as tools:
            stage = "list tools. Check that the selected launcher serves Assistant MCP"
            async with asyncio.timeout(CALL_TIMEOUT):
                inventory = await tools.list_tools()
            available = {tool.name: tool for tool in inventory}
            if len(available) != len(inventory):
                raise DiagnosticError("The MCP server advertised duplicate tool names.")
            required = {"connect_assistant", "list_studies", "open_study", "get_study_context"}
            required.add("get_active_context" if config.mode == "desktop" else "get_agent_capabilities")
            if not required <= available.keys() or (
                config.mode != "desktop" and ("read_open_notebook" in available) != (config.mode == "project-live")
            ):
                raise DiagnosticError("The MCP server does not advertise the expected Assistant tools for this mode.")

            stage = {
                "desktop": "connect to Desktop. Open Assistant and check Settings → External agents",
                "project-live": "connect to the project. Start local JupyterLab and check the project’s MCP grant",
                "project-saved": "connect to the project. Check that its MCP grant is enabled",
            }[config.mode]
            connect_args = {}
            if WINDOWS and config.mode == "desktop":
                props = available["connect_assistant"].inputSchema.get("properties", {})
                no_start = props.get("start_desktop") if isinstance(props, dict) else None
                if not isinstance(no_start, dict) or no_start.get("type") != "boolean":
                    raise DiagnosticError("Update Assistant Desktop and export its MCP configuration again. "
                                          "On Windows the diagnostic requires Desktop to be open already.")
                connect_args["start_desktop"] = False
            async with asyncio.timeout(CONNECT_TIMEOUT):
                status = await tools.direct_call_tool("connect_assistant", connect_args)
            if not isinstance(status, dict) or status.get("status") != "connected":
                raise DiagnosticError(f"Could not {stage}.")
            if status.get("workspace_selected") is not True:
                raise DiagnosticError("Select an Assistant workspace locally and try again.")
            mode = {"project-live": "jupyterlab", "project-saved": "saved"}.get(config.mode)
            if mode and status.get("mode") != mode:
                raise DiagnosticError("The project reported a different connection mode. Check the launcher.")

            output = []
            if study_id is not None:
                stage = "verify the study ID against the active workspace and MCP access"
                async with asyncio.timeout(CALL_TIMEOUT):
                    listing = await tools.direct_call_tool("list_studies", {})
                studies = listing.get("studies") if isinstance(listing, dict) else None
                if not isinstance(studies, list):
                    raise DiagnosticError(f"Could not {stage}.")
                matches = 0
                for item in studies:
                    if not isinstance(item, dict) or "study_id" not in item:
                        raise DiagnosticError(f"Could not {stage}.")
                    listed_id = item["study_id"]
                    if config.mode == "desktop" and listed_id is None:
                        continue  # Older Desktop studies can have no saved identity.
                    if not isinstance(listed_id, str) or not listed_id:
                        raise DiagnosticError(f"Could not {stage}.")
                    matches += listed_id == study_id
                if matches == 0:
                    raise DiagnosticError("The study ID was not found. Use an exact ID from the active workspace.")
                if matches > 1:
                    raise DiagnosticError("The study ID is ambiguous in the active workspace.")
                output.append(f"Study checked by ID: {study_id!r}")

            if mode:
                stage = "check project capabilities. Verify that MCP access and the target are still active"
                live = config.mode == "project-live"
                scoped = live and study_id is not None
                capability_args = {"study_id": study_id} if scoped else {}
                async with asyncio.timeout(CALL_TIMEOUT):
                    capabilities = await tools.direct_call_tool("get_agent_capabilities", capability_args)
                if (not isinstance(capabilities, dict) or capabilities.get("saved_context") is not True
                        or capabilities.get("live_notebook") is not live):
                    raise DiagnosticError(f"Could not {stage}.")
                if scoped:
                    sharing = capabilities.get("document")
                    if sharing not in ("shared", "unshared", "ambiguous"):
                        raise DiagnosticError("The project did not report sharing for this study. "
                                              "Check the Lab extension version and restart JupyterLab.")
                    output.append(f"Live notebook sharing: {sharing}")
            stage = "close the MCP launcher cleanly"
    except DiagnosticError:
        raise
    except (OSError, ValueError, RuntimeError, ClientError, FastMCPError, McpError,
            BrokenResourceError, ClosedResourceError, EndOfStream, ExceptionGroup):
        raise DiagnosticError(f"Could not {stage}.") from None
    names = ", ".join(sorted(name for name in available if re.fullmatch(r"[A-Za-z0-9_-]{1,128}", name)))
    return [f"MCP connected ({config.mode})", f"Advertised tools: {names}", *output]
