"""Resolve an explicitly selected local MCP launcher."""

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

PROJECT_COMMAND = "spectrochempy-assistant-project"
WINDOWS = os.name == "nt"
MAX_CONFIG_BYTES = 64 * 1024
MCP_STARTUP_TIMEOUT = 90
Mode = Literal["desktop", "project-live", "project-saved"]


@dataclass(frozen=True)
class ConnectionConfig:
    mode: Mode
    command: Path
    args: tuple[str, ...]
    reset_pyinstaller: bool = False
    startup_timeout: int = MCP_STARTUP_TIMEOUT


def _is_executable(path: Path) -> bool:
    try:
        return path.is_file() and os.access(path, os.X_OK)
    except (OSError, ValueError):
        return False


def executable(path: Path) -> Path:
    # Keep a virtual environment's launcher path even when it is a symlink.
    if not path.is_absolute():
        raise ValueError("Use an absolute path for the MCP launcher.")
    if WINDOWS and path.suffix.lower() != ".exe":
        raise ValueError("Use the .exe MCP launcher on Windows, without a script wrapper.")
    if not _is_executable(path):
        raise ValueError("The MCP launcher is missing or not executable. Check its path.")
    return path


def desktop_config(path: Path) -> ConnectionConfig:
    try:
        path = path.expanduser()
        if not path.is_file():
            raise ValueError
        with path.open("rb") as stream:
            data = stream.read(MAX_CONFIG_BYTES + 1)
        if len(data) > MAX_CONFIG_BYTES:
            raise ValueError
        record = json.loads(data.decode("utf-8-sig"))
    except (OSError, ValueError, RuntimeError):
        raise ValueError("Read a valid small JSON export from Desktop’s Other MCP client settings.") from None

    if (
        not isinstance(record, dict)
        or record.get("name") != "spectrochempy_assistant"
        or record.get("type") != "stdio"
        or record.keys() - {"name", "type", "command", "args", "env"}
    ):
        raise ValueError("Use Desktop’s flat stdio JSON export for Other MCP client.")
    command = record.get("command")
    args = record.get("args")
    if (
        not isinstance(command, str) or not command or "\0" in command
        or not isinstance(args, list)
        or any(not isinstance(arg, str) or "\0" in arg for arg in args)
    ):
        raise ValueError("The MCP export must contain an executable path and a list of string arguments.")
    env = record.get("env", {})
    if env not in ({}, {"PYINSTALLER_RESET_ENVIRONMENT": "1"}):
        raise ValueError("The Desktop MCP export contains unsupported environment settings.")
    return ConnectionConfig("desktop", executable(Path(command)), tuple(args), bool(env))


def project_config(project: Path, launcher: Path | None, *, saved_only: bool) -> ConnectionConfig:
    try:
        project = project.expanduser().absolute()
        usable = project.is_dir()
    except (OSError, ValueError, RuntimeError):
        usable = False
    if not usable:
        raise ValueError("Choose an existing Assistant project directory.")
    if launcher is None:
        name = f"{PROJECT_COMMAND}.exe" if WINDOWS else PROJECT_COMMAND
        for directory in os.get_exec_path():
            if Path(directory).is_absolute():
                candidate = Path(directory) / name
                if _is_executable(candidate):
                    launcher = candidate
                    break
    if launcher is None:
        raise ValueError("Install the Assistant Lab MCP extra or specify --project-launcher with its absolute path.")
    args = ("mcp", "serve", str(project))
    if saved_only:
        return ConnectionConfig("project-saved", executable(launcher), (*args, "--saved-only"))
    return ConnectionConfig("project-live", executable(launcher), args)
