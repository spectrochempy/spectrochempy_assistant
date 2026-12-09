"""Discover the MCP endpoint belonging to this Jupyter process."""

import json
import time
from pathlib import Path
from urllib.parse import urlsplit

CONFIG_HOOK = "from scpy_installer_save_bridge.mcp_connection import configure_mcp\nconfigure_mcp(c)\n"


def configure_mcp(config):
    tools = list(config.MCPExtensionApp.get("mcp_tools", []))
    tool = "scpy_installer_save_bridge.active_context:get_active_study_context"
    if tool not in tools:
        config.MCPExtensionApp.mcp_tools = [*tools, tool]
    if "persona_manager_class" in config.PersonaManagerExtension:
        return
    config.PersonaManagerExtension.persona_manager_class = "scpy_installer_save_bridge.mcp_persona_manager.PersonaManager"
    config.PersonaManager.mcp_started = time.time()


def ensure_workspace_config(root):
    path = Path(root) / "config" / "jupyter" / "jupyter_server_config.py"
    if not path.is_file() or path.is_symlink():
        return
    previous = path.read_text(encoding="utf-8")
    if CONFIG_HOOK in previous or not previous.startswith("c = get_config()"):
        return
    backup = path.with_name(path.name + ".before-mcp-discovery")
    if not backup.exists() and not backup.is_symlink():
        backup.write_text(previous, encoding="utf-8")
    path.write_text(previous.rstrip() + "\n\n" + CONFIG_HOOK, encoding="utf-8")


def resolve_server_url(runtime_dir, pid, started, *, timeout=10):
    path = Path(runtime_dir) / f"jpserver-mcp-{pid}.json"
    deadline = time.monotonic() + timeout
    while True:
        try:
            if path.stat().st_mtime < started:
                raise ValueError("Old runtime record")
            record = json.loads(path.read_text(encoding="utf-8"))
            target = urlsplit(record["url"])
            if (record.get("pid") != pid or target.scheme != "http"
                    or target.hostname not in {"localhost", "127.0.0.1", "::1"}
                    or not target.port or target.username or target.password or target.query or target.fragment
                    or target.path != "/mcp"):
                raise ValueError("Invalid local MCP endpoint")
            return record["url"]
        except (OSError, ValueError, KeyError, TypeError):
            if time.monotonic() >= deadline:
                raise RuntimeError("The Jupyter MCP tools are not ready for this server. Check logs/jupyter.log and reopen the chat.") from None
            time.sleep(0.1)
