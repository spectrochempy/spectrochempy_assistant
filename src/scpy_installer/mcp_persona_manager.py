"""Keep native chat/browser routing while discovering Jupyter's MCP port."""

import importlib.util
import os

from jupyter_ai_persona_manager.persona_manager import PersonaManager as NativePersonaManager
from jupyter_core.paths import jupyter_runtime_dir
from traitlets import Float
from traitlets import default

from .mcp_connection import resolve_server_url


class PersonaManager(NativePersonaManager):
    mcp_started = Float(0).tag(config=True)

    @default("builtin_mcp_servers")
    def _runtime_mcp_servers(self):
        if importlib.util.find_spec("jupyter_server_mcp") is None:
            return []
        endpoint = resolve_server_url(jupyter_runtime_dir(), os.getpid(), self.mcp_started, timeout=0)
        return [{"type": "http", "name": "Jupyter MCP Server", "url": endpoint, "headers": []}]
