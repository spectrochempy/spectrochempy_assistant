export function notebookRelayUrl(location, baseUrl, notebook) {
  const url = new URL(baseUrl, location.href);
  if (url.origin !== location.origin) {
    throw new Error('The local notebook relay must use the JupyterLab page origin.');
  }
  url.pathname = url.pathname.replace(/\/$/, '') + '/scpy-assistant/agent-notebook';
  url.search = new URLSearchParams({ notebook });
  url.hash = '';
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
  return url;
}
