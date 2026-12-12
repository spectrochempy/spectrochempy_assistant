const { createServer } = require('node:http');
const { randomBytes } = require('node:crypto');
const fs = require('node:fs/promises');
const path = require('node:path');

const serverName = 'spectrochempy_assistant';
const toml = value => JSON.stringify(value).replaceAll('\x7f', '\\u007f');

function agentConfiguration(client, controller, profile, launch, packaged) {
  const args = [...controller.prefix, 'agent-mcp', profile, '--desktop-command', JSON.stringify(launch)];
  const env = packaged ? {PYINSTALLER_RESET_ENVIRONMENT: '1'} : undefined;
  if (client === 'codex') {
    return [
      `[mcp_servers.${serverName}]`,
      `command = ${toml(controller.executable)}`,
      `args = ${toml(args)}`,
      'tool_timeout_sec = 1230',
      ...(env ? [`env = { PYINSTALLER_RESET_ENVIRONMENT = "1" }`] : []),
    ].join('\n') + '\n';
  }
  const stdio = {type: 'stdio', command: controller.executable, args, env};
  let config;
  switch (client) {
    case 'claude':
      config = {mcpServers: {[serverName]: stdio}};
      break;
    case 'opencode':
    case 'opencode-v2': {
      const entry = {type: 'local', command: [controller.executable, ...args], environment: env};
      config = client === 'opencode'
        ? {mcp: {[serverName]: {...entry, timeout: 1230000}}}
        : {mcp: {servers: {[serverName]: {...entry, protocol: 'legacy'}}}};
      break;
    }
    case 'vibe':
      return [
        '[[mcp_servers]]',
        `name = ${toml(serverName)}`,
        'transport = "stdio"',
        `command = ${toml(controller.executable)}`,
        `args = ${toml(args)}`,
        'tool_timeout_sec = 1230',
        ...(env ? ['env = { PYINSTALLER_RESET_ENVIRONMENT = "1" }'] : []),
      ].join('\n') + '\n';
    case 'other':
      config = {name: serverName, ...stdio};
      break;
    default:
      throw new Error('Choose an MCP client.');
  }
  return JSON.stringify(config, null, 2);
}

function agentBridge(profile, dispatch) {
  const filename = path.join(profile, 'agent-endpoint.json');
  let server;
  return {
    async start() {
      if (server) return;
      const token = randomBytes(32).toString('hex');
      const listener = createServer(async (req, res) => {
        res.setHeader('Cache-Control', 'no-store');
        res.setHeader('Content-Type', 'application/json');
        if (req.method !== 'POST' || req.url !== '/assistant' ||
            req.headers.host !== `127.0.0.1:${listener.address()?.port}` ||
            req.headers.authorization !== `Bearer ${token}`) {
          res.writeHead(404).end('{}');
          return;
        }
        try {
          let body = '';
          req.setEncoding('utf8');
          for await (const chunk of req) {
            body += chunk;
            if (body.length > 300000) {
              res.writeHead(413).end('{}');
              return;
            }
          }
          res.end(JSON.stringify({result: await dispatch(JSON.parse(body))}));
        } catch (error) {
          res.end(JSON.stringify({error: error.message || 'Assistant operation failed.'}));
        }
      });
      listener.requestTimeout = 10000;
      await new Promise((resolve, reject) => {
        listener.once('error', reject);
        listener.listen(0, '127.0.0.1', resolve);
      });
      listener.unref();
      server = listener;
      try {
        const temporary = filename + '.' + token.slice(0, 12);
        await fs.writeFile(temporary, JSON.stringify({port: listener.address().port, token}), {mode: 0o600, flag: 'wx'});
        await fs.rename(temporary, filename);
      } catch (error) {
        this.stop();
        throw error;
      }
    },
    stop() {
      server?.close();
      server?.closeAllConnections();
      server = undefined;
    },
  };
}

module.exports = {agentBridge, agentConfiguration};
