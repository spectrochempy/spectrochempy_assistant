const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { test } = require('node:test');
const { agentBridge, agentConfiguration } = require('./agent-bridge.cjs');

test('local MCP bridge requires its profile token and can be disabled', async () => {
  const profile = await fs.mkdtemp(path.join(os.tmpdir(), 'assistant-mcp-'));
  const bridge = agentBridge(profile, async request => ({action: request.action}));
  try {
    await bridge.start();
    const file = path.join(profile, 'agent-endpoint.json');
    if (process.platform !== 'win32') assert.equal((await fs.stat(file)).mode & 0o777, 0o600);
    const {port, token} = JSON.parse(await fs.readFile(file, 'utf8'));
    const url = `http://127.0.0.1:${port}/assistant`;
    const call = (credential, body = '{"action":"connect"}') => fetch(url, {
      method: 'POST', headers: {authorization: 'Bearer ' + credential}, body,
    });
    assert.equal((await call('wrong')).status, 404);
    assert.deepEqual(await (await call(token)).json(), {result: {action:'connect'}});
    bridge.stop();
    await assert.rejects(call(token));
  } finally {
    bridge.stop();
    await fs.rm(profile, {recursive:true, force:true});
  }
});

test('both client configurations point at the same profile and launcher', () => {
  const controller = {executable: '/app/controller', prefix: []};
  const profile = '/private/test profile';
  const launch = ['/app/Assistant'];
  const {mcpServers} = JSON.parse(agentConfiguration('claude', controller, profile, launch, true));
  assert.deepEqual(mcpServers.spectrochempy_assistant, {
    type:'stdio', command:controller.executable, args:['agent-mcp', profile, '--desktop-command', JSON.stringify(launch)],
    env:{PYINSTALLER_RESET_ENVIRONMENT:'1'},
  });
  const codex = agentConfiguration('codex', controller, profile, launch, true);
  assert.match(codex, /\[mcp_servers\.spectrochempy_assistant\]/);
  assert.match(codex, /tool_timeout_sec = 1230/);
  assert.throws(() => agentConfiguration('invalid',controller,profile,launch,false));
});

test('OpenCode, Vibe and custom clients use the same local stdio command', () => {
  const controller = {executable: '/app/controller', prefix: []};
  const profile = '/private/test profile';
  const launch = ['/app/Assistant'];
  const emit = client => agentConfiguration(client, controller, profile, launch, true);
  const versions = [JSON.parse(emit('opencode')).mcp, JSON.parse(emit('opencode-v2')).mcp.servers];
  const [v1, v2] = versions.map(config => config.spectrochempy_assistant);
  const other = JSON.parse(emit('other'));
  assert.equal(other.name, 'spectrochempy_assistant');
  assert.equal(other.type, 'stdio');
  for (const entry of [v1, v2]) {
    assert.equal(entry.type, 'local');
    assert.deepEqual(entry.command, [other.command, ...other.args]);
    assert.deepEqual(entry.environment, other.env);
  }
  assert.equal(v1.timeout, 1230000);
  assert.equal(v2.protocol, 'legacy');
  assert.match(emit('vibe'), /\[\[mcp_servers\]\]/);
  assert.match(emit('vibe'), /transport = "stdio"/);
  assert.match(emit('vibe'), /tool_timeout_sec = 1230/);
});
