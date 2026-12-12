"""A stable stdio MCP server for a user-configured Assistant Desktop profile."""

import json
import os
import re
import subprocess
import time
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from typing import Literal

from scpy_installer.core import clean_environment


class AssistantUnavailable(RuntimeError):
    """The Desktop endpoint is not ready."""


class AssistantConnection:
    def __init__(self, profile, launch):
        self.profile = profile.resolve()
        self.launch = launch

    def request(self, action, **arguments):
        try:
            path = self.profile / "agent-endpoint.json"
            if path.is_symlink() or (os.name == "posix" and path.stat().st_mode & 0o077):
                raise ValueError("Invalid endpoint permissions")
            endpoint = json.loads(path.read_text(encoding="utf-8"))
            port, token = endpoint["port"], endpoint["token"]
            if type(port) is not int or not 1 <= port <= 65535 or not re.fullmatch(r"[a-f0-9]{64}", token):
                raise ValueError("Invalid endpoint")
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise AssistantUnavailable("Assistant is unavailable. Call connect_assistant first.") from error
        connection = HTTPConnection("127.0.0.1", port, timeout={"connect": 2, "open_study": 1200}.get(action, 30))
        try:
            connection.request(
                "POST", "/assistant", json.dumps({"action": action, **arguments}),
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            )
            response = connection.getresponse()
            if response.status != 200:
                raise AssistantUnavailable("Assistant is unavailable. Call connect_assistant first.")
            result = json.loads(response.read(2_000_000))
        except (OSError, HTTPException, ValueError) as error:
            raise AssistantUnavailable("Assistant is unavailable. Call connect_assistant first.") from error
        finally:
            connection.close()
        if "error" in result:
            raise RuntimeError(result["error"])
        return result["result"]

    def connect(self):
        try:
            return self.request("connect")
        except AssistantUnavailable:
            pass
        try:
            state = json.loads((self.profile / "workspace.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise RuntimeError("Enable the local MCP connection from Assistant settings first.") from error
        if state.get("agentConnectionEnabled") is not True:
            raise RuntimeError("Enable the local MCP connection from Assistant settings first.")
        env = dict(clean_environment(), SCPY_DESKTOP_PROFILE=str(self.profile))
        env.pop("SCPY_DESKTOP_WORKSPACE", None)
        env.pop("ELECTRON_RUN_AS_NODE", None)
        if hasattr(os, "setsid"):
            options = {"start_new_session": True}
        else:
            options = {"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
        try:
            subprocess.Popen(self.launch, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, env=env, **options)
        except OSError as error:
            raise RuntimeError("Could not start Assistant. Check the application path in the MCP configuration.") from error
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            time.sleep(0.25)
            try:
                return self.request("connect")
            except AssistantUnavailable:
                pass
        raise AssistantUnavailable("Assistant did not become ready. Open it manually and retry.")


def serve(profile: Path, launch):
    from mcp.server.fastmcp import FastMCP
    from mcp.types import ToolAnnotations

    if (not isinstance(launch, list) or not launch or
            not all(isinstance(part, str) and part for part in launch) or not Path(launch[0]).is_absolute()):
        raise ValueError("Copy the Desktop MCP configuration again from Assistant settings.")
    assistant = AssistantConnection(profile, launch)
    server = FastMCP("SpectroChemPy Assistant")

    @server.tool()
    def connect_assistant() -> dict:
        """Connect to Assistant Desktop, starting the local application if necessary."""
        return assistant.connect()

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
    def list_studies() -> dict:
        """List studies in the selected Assistant workspace."""
        return assistant.request("list_studies")

    @server.tool()
    def open_study(study: str, selector: Literal["auto", "id", "title"] = "auto") -> dict:
        """Open a study by its exact title or ID.

        If a title or ID matches several studies, ask which the user wants,
        then use its exact ID from list_studies with selector="id".

        Keep the returned study_handle for subsequent reads. Selecting another
        tab in JupyterLab does not change any handle. Open a different study when
        the user explicitly asks to switch or compare studies.
        """
        return assistant.request("open_study", study=study, selector=selector)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
    def get_study_context(study_handle: str) -> dict:
        """Read the selected source and saved guide steps for this study handle."""
        return assistant.request("get_study_context", handle=study_handle)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
    def read_open_notebook(study_handle: str, offset: int = 0) -> dict:
        """Read live cells and text outputs, including unsaved edits, for this study handle.

        Follow next_offset to continue. This tool runs no cells and saves nothing.
        If the notebook was closed, ask to reopen the study.
        """
        return assistant.request("read_open_notebook", handle=study_handle, offset=offset)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
    def read_notebook_cell(study_handle: str, cell: int, output: int | None = None,
                           text_offset: int = 0) -> dict:
        """Read a cell's source or one text output by zero-based index.

        Follow next_text_offset to retrieve the rest of long text. Use
        output_count to find output entries omitted from the notebook preview.
        Cell and output indices refer to the current open notebook.
        """
        return assistant.request("read_notebook_cell", handle=study_handle, cell=cell,
                                 output=output, text_offset=text_offset)

    server.run(transport="stdio")
