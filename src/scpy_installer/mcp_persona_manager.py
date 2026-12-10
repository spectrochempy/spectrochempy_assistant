"""Keep native chat/browser routing while discovering Jupyter's MCP port."""

import asyncio
from dataclasses import replace
import importlib.util
import json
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
        endpoint = resolve_server_url(
            jupyter_runtime_dir(), os.getpid(), self.mcp_started, timeout=0
        )
        return [{"type": "http", "name": "Jupyter MCP Server", "url": endpoint, "headers": []}]

    def on_chat_message(self, chat_id, message):
        from .active_context import study_for_manager

        study = study_for_manager(self)
        if not study:
            return super().on_chat_message(chat_id, message)
        persona_id = (message.metadata or {}).get(self.TO_PERSONA_METADATA_KEY)
        persona = self.personas.get(persona_id) if persona_id else None
        if persona:
            self.event_loop.create_task(self._with_study_context(persona, message, study))

    async def _with_study_context(self, persona, message, study):
        from jupyter_server.serverapp import ServerApp

        try:
            service = ServerApp.instance().web_app.settings["scpy_active_context"]
            context = await service.from_browser(
                study, (message.metadata or {}).get("web_client_id")
            )
        except (ValueError, KeyError, RuntimeError, asyncio.TimeoutError) as error:
            persona.send_message(
                "Study context unavailable. No request was sent to the model. " + str(error)
            )
            return
        attached = (
            message.body
            + "\n\n<assistant-study-context>\n"
            + json.dumps(context, ensure_ascii=False)
            + "\n</assistant-study-context>"
        )
        await persona.on_message(replace(message, body=attached))
