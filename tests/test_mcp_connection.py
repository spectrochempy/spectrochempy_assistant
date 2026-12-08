import json
import time
import zipfile

import pytest
from traitlets.config import Config

from scpy_installer.mcp_connection import CONFIG_HOOK
from scpy_installer.mcp_connection import configure_mcp
from scpy_installer.mcp_connection import ensure_workspace_config
from scpy_installer.mcp_connection import resolve_server_url
from scpy_installer.save_bridge import make_wheel


def test_config_uses_native_http_manager_and_preserves_explicit_class():
    config = Config({"PersonaManager":{"default_persona_id":"chosen-agent"}})
    configure_mcp(config)
    assert config.PersonaManagerExtension.persona_manager_class == 'scpy_installer_save_bridge.mcp_persona_manager.PersonaManager'
    assert 0 < config.PersonaManager.mcp_started <= time.time()
    assert 'builtin_mcp_servers' not in config.PersonaManager
    assert config.PersonaManager.default_persona_id == 'chosen-agent'
    config.PersonaManagerExtension.persona_manager_class = 'custom.Manager'
    configure_mcp(config)
    assert config.PersonaManagerExtension.persona_manager_class == 'custom.Manager'


def test_same_workspace_servers_cannot_steal_each_others_connection(tmp_path):
    for pid, port in [(123, 35001),(456, 35002)]:
        (tmp_path/f'jpserver-mcp-{pid}.json').write_text(json.dumps({'pid':pid,'url':f'http://localhost:{port}/mcp','root_dir':'same-workspace'}))
    assert resolve_server_url(tmp_path,456,0,timeout=0) == 'http://localhost:35002/mcp'
    with pytest.raises(RuntimeError, match='not ready'):
        resolve_server_url(tmp_path,789,0,timeout=0)


@pytest.mark.parametrize('url', ['http://localhost:0/mcp','https://outside.example/mcp','http://localhost:3001/other','http://localhost:3001/mcp?token=secret'])
def test_no_zero_port_or_remote_endpoint_and_no_stale_record(tmp_path, url):
    record=tmp_path/'jpserver-mcp-123.json'
    record.write_text(json.dumps({'pid':123,'url':url}))
    with pytest.raises(RuntimeError, match='not ready'):
        resolve_server_url(tmp_path,123,0,timeout=0)
    record.write_text(json.dumps({'pid':123,'url':'http://localhost:35001/mcp'}))
    with pytest.raises(RuntimeError, match='not ready'):
        resolve_server_url(tmp_path,123,time.time()+10,timeout=0)


def test_existing_managed_configuration_upgrade_is_narrow_and_idempotent(tmp_path):
    path=tmp_path/'config/jupyter/jupyter_server_config.py'
    path.parent.mkdir(parents=True)
    custom='c = get_config()\nc.MCPExtensionApp.mcp_port = 0\nc.ServerApp.custom_display_url = "custom"\n'
    path.write_text(custom)
    ensure_workspace_config(tmp_path)
    assert path.read_text() == custom+'\n'+CONFIG_HOOK
    assert path.with_name(path.name+'.before-mcp-discovery').read_text() == custom
    ensure_workspace_config(tmp_path)
    assert path.read_text().count(CONFIG_HOOK) == 1
    path.write_text('# independently maintained\n')
    ensure_workspace_config(tmp_path)
    assert path.read_text() == '# independently maintained\n'


def test_distributed_bridge_includes_the_runtime_manager(tmp_path):
    wheel=make_wheel(tmp_path)
    with zipfile.ZipFile(wheel) as archive:
        assert 'scpy_installer_save_bridge/mcp_connection.py' in archive.namelist()
        assert 'scpy_installer_save_bridge/mcp_persona_manager.py' in archive.namelist()
