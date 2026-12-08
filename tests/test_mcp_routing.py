"""Optional integration contracts, run with the installed Jupyter AI profile."""

import asyncio
import json
import os
from types import SimpleNamespace

import pytest

pytest.importorskip('jupyter_ai_persona_manager')
pytest.importorskip('jupyter_server_mcp')
from jupyter_ai_persona_manager.base_persona import BasePersona
from jupyter_server_mcp import client_routing
from jupyterlab_commands_toolkit import tools
from traitlets.config import Config
from traitlets.config import LoggingConfigurable

from scpy_installer.mcp_connection import configure_mcp
from scpy_installer.mcp_persona_manager import PersonaManager as MCPPersonaManager


def manager_for_test(config):
    manager = MCPPersonaManager.__new__(MCPPersonaManager)
    LoggingConfigurable.__init__(manager, config=config)
    manager.chat = SimpleNamespace(get_id=lambda:'study-chat')
    manager.get_dotjupyter_dir = lambda:None
    return manager


def test_runtime_http_default_retains_native_identity_and_targets_only_originating_browser(tmp_path, monkeypatch):
    monkeypatch.setenv('JUPYTER_RUNTIME_DIR', str(tmp_path))
    config=Config()
    configure_mcp(config)
    record = tmp_path/f'jpserver-mcp-{os.getpid()}.json'
    record.write_text(json.dumps({'pid':os.getpid(),'url':'http://localhost:35667/mcp'}))
    published = config.PersonaManager.mcp_started + 1
    os.utime(record, (published, published))
    manager=manager_for_test(config)
    settings=manager.get_mcp_settings()
    assert settings.mcp_servers[0].url == 'http://localhost:35667/mcp'
    persona=SimpleNamespace(parent=manager,id='codex',processing_message=SimpleNamespace(metadata={'web_client_id':'browser-A'}))
    stamped=BasePersona._inject_identity_headers(persona,settings)
    headers={header.name.lower():header.value for header in stamped.mcp_servers[0].headers}
    assert headers['x-jupyter-chat-id'] == 'study-chat'
    assert headers['x-jupyterai-persona-id'] == 'codex'
    monkeypatch.setattr(client_routing,'get_http_headers',lambda:headers)
    middleware=client_routing.ClientRoutingMiddleware(lambda:{'jupyter-ai':{'persona-managers':{'study-chat':SimpleNamespace(personas={'codex':persona})}}})
    emitted=[]
    fake_server=SimpleNamespace(io_loop=SimpleNamespace(call_later=lambda delay,fn,**kwargs:emitted.append(kwargs['data'])),event_logger=SimpleNamespace(emit=lambda **kwargs:None))
    monkeypatch.setattr(tools.ServerApp,'instance',lambda:fake_server)
    async def command(context):
        tools.emit({'command_id':'edit-cell'})
    async def run():
        await middleware.on_call_tool(None,command)
        persona.processing_message.metadata['web_client_id']='browser-B'
        await middleware.on_call_tool(None,command)
    asyncio.run(run())
    assert [event['client_id'] for event in emitted] == ['browser-A','browser-B']
    assert tools.target_client_id.get() is None


def test_explicit_parent_builtin_settings_survive_custom_manager_default():
    config=Config({'PersonaManager':{'builtin_mcp_servers':[]}})
    configure_mcp(config)
    assert manager_for_test(config).get_mcp_settings() is None


def test_later_native_configuration_overrides_keep_their_precedence():
    from jupyter_ai_persona_manager.extension import PersonaManagerExtension

    config=Config({'PersonaManager':{'default_persona_id':'file-choice','builtin_mcp_servers':[{'name':'custom','command':'custom','args':[]}]}})
    configure_mcp(config)
    config.merge(Config({'PersonaManager':{'default_persona_id':'command-line-choice','builtin_mcp_servers':[]}}))
    manager=manager_for_test(config)
    assert manager.default_persona_id == 'command-line-choice'
    assert manager.get_mcp_settings() is None
    extension=SimpleNamespace(config=config,persona_manager_class=MCPPersonaManager)
    assert PersonaManagerExtension._default_persona_id(extension) == 'command-line-choice'
