const { WebContentsView, shell, net } = require('electron');

const resources = Object.freeze({
  documentation: { title: 'Documentation', url: 'https://www.spectrochempy.fr/' },
  github: { title: 'GitHub', url: 'https://github.com/spectrochempy/spectrochempy' },
  issues: { title: 'Report an issue', url: 'https://github.com/spectrochempy/spectrochempy/issues' },
});

const toolbarHeight = 58;
const restrictedSessions = new WeakSet();

const docsOrigin = new URL(resources.documentation.url).origin;
const galleryPage = /^\/([a-zA-Z0-9._-]+)\/gettingstarted\/examples\/gallery\/.+\/([a-zA-Z0-9_-]+)\.html$/;
const maxNotebookBytes = 2 * 1024 * 1024;

async function downloadNotebook(url) {
  const response = await net.fetch(url, { redirect: 'error', signal: AbortSignal.timeout(15000) });
  if (!response.ok || !response.body) throw new Error('The gallery notebook could not be downloaded.');
  const reader = response.body.getReader();
  const chunks = [];
  let size = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > maxNotebookBytes) throw new Error('This gallery notebook is too large to import.');
      chunks.push(Buffer.from(value));
    }
  } finally {
    await reader.cancel().catch(() => {});
  }
  try {
    return JSON.parse(Buffer.concat(chunks).toString('utf8'));
  } catch {
    throw new Error('The downloaded file is not a Jupyter notebook.');
  }
}

function resourceView(win) {
  let current;

  function layout() {
    if (!current) return;
    const [width, height] = win.getContentSize();
    current.view.setBounds({ x: 0, y: toolbarHeight, width, height: Math.max(0, height - toolbarHeight) });
  }

  function close() {
    if (!current) return;
    const { view } = current;
    current = undefined;
    if (!win.isDestroyed()) {
      win.contentView.removeChildView(view);
      win.webContents.send('scpy:resource-view', null);
    }
    if (!view.webContents.isDestroyed()) view.webContents.close();
  }

  function open(resource, templates = {}) {
    close();
    const origin = new URL(resource.url).origin;
    const allowed = value => {
      try {
        const url = new URL(value);
        return url.origin === origin && !url.username && !url.password;
      } catch {
        return false;
      }
    };
    const imports = new Map(Object.entries(templates).map(([key, { url }]) => {
      const page = new URL(url);
      return [page.origin + page.pathname, key];
    }));
    const view = new WebContentsView({
      webPreferences: {
        partition: 'scpy-resources-' + new URL(origin).hostname,
        nodeIntegration: false,
        contextIsolation: true,
        sandbox: true,
      },
    });
    const contents = view.webContents;
    const entry = { view, resource, allowed };
    current = entry;
    let message = '';
    let loaded = false;
    let notebook;
    let scan = 0;
    async function discoverNotebook() {
      const visit = ++scan;
      const location = contents.getURL();
      if (!allowed(location)) return;
      const page = new URL(location);
      const match = page.origin === docsOrigin && galleryPage.exec(page.pathname);
      if (!match || match[2] === "index") return;
      const [, version, stem] = match;
      const found = await contents.executeJavaScriptInIsolatedWorld(1001, [{
        code: `Array.from(document.querySelectorAll('a[href]'), link => link.href)
          .filter(href => href.endsWith('.ipynb')).slice(0, 40)`,
      }]).catch(() => []);
      if (current !== entry || visit !== scan || contents.getURL() !== location) return;
      for (const candidate of found) {
        if (!URL.canParse(candidate)) continue;
        const url = new URL(candidate);
        const pieces = url.pathname.split('/');
        if (url.origin === docsOrigin && !url.username && !url.password && !url.search && !url.hash &&
            pieces.length === 5 && pieces[1] === version && pieces[2] === '_downloads' &&
            /^[a-f0-9]{32}$/.test(pieces[3]) && pieces[4] === stem + '.ipynb') {
          notebook = { url: url.href, page: page.origin + page.pathname, title: contents.getTitle().split(' — ')[0] };
          break;
        }
      }
      entry.notebook = notebook;
      report('');
    }
    const report = (next = message) => {
      message = next;
      if (current !== entry || win.isDestroyed()) return;
      let importKey;
      const location = contents.getURL();
      if (loaded && allowed(location)) {
        const page = new URL(location);
        const identity = page.origin + page.pathname;
        importKey = imports.get(identity);
        if (notebook?.page !== identity) notebook = entry.notebook = undefined;
      }
      entry.importKey = importKey;
      win.webContents.send('scpy:resource-view', {
        title: resource.title, message, back: contents.navigationHistory.canGoBack(), canImport: Boolean(importKey || notebook),
      });
    };
    for (const event of ['will-navigate', 'will-redirect']) {
      contents.on(event, details => {
        if (allowed(details.url)) return;
        details.preventDefault();
        report('This link leaves the current site. Open the page in your browser to follow it.');
      });
    }
    contents.setWindowOpenHandler(({ url }) => {
      if (allowed(url)) void contents.loadURL(url).catch(() => {});
      else report('This link leaves the current site. Open the page in your browser to follow it.');
      return { action: 'deny' };
    });
    const session = contents.session;
    if (!restrictedSessions.has(session)) {
      restrictedSessions.add(session);
      session.setPermissionRequestHandler((_contents, _permission, callback) => callback(false));
      session.setPermissionCheckHandler(() => false);
      session.on('will-download', event => event.preventDefault());
    }
    contents.on('did-start-loading', () => {
      loaded = false;
      notebook = entry.notebook = undefined;
      entry.importKey = undefined;
      scan++;
      report('Loading…');
    });
    contents.on('did-navigate-in-page', (_event, _url, isMainFrame) => {
      if (!isMainFrame) return;
      loaded = true;
      report('');
      if (!notebook) void discoverNotebook();
    });
    contents.on('did-fail-load', (_event, code, _description, _url, isMainFrame) => {
      if (code !== -3 && isMainFrame && current === entry) {
        loaded = false;
        view.setVisible(false);
        report('Could not load this page. Try again or open it in your browser.');
      }
    });
    contents.on('did-finish-load', () => {
      if (current !== entry) return;
      loaded = true;
      view.setVisible(true);
      report('');
      void discoverNotebook();
    });
    view.setVisible(false);
    win.contentView.addChildView(view);
    layout();
    report('Loading…');
    void contents.loadURL(resource.url).catch(() => {});
  }

  function navigate(action) {
    if (!current) return;
    const { view, resource, allowed } = current;
    const contents = view.webContents;
    if (action === 'back' && contents.navigationHistory.canGoBack()) contents.navigationHistory.goBack();
    if (action === 'reload') {
      const currentURL = contents.getURL();
      void contents.loadURL(allowed(currentURL) ? currentURL : resource.url).catch(() => {});
    }
    if (action === 'browser') {
      const currentURL = contents.getURL();
      return shell.openExternal(allowed(currentURL) ? currentURL : resource.url);
    }
  }

  async function prepareImport() {
    const entry = current;
    if (entry?.importKey) return { key: entry.importKey };
    if (!entry?.notebook) throw new Error('This page has no importable gallery notebook.');
    const { url, page, title } = entry.notebook;
    const notebook = await downloadNotebook(url);
    if (entry !== current || entry.notebook?.url !== url) throw new Error('The example page changed. Try again.');
    return { notebook, source: page, title };
  }

  return { open, close, layout, navigate, prepareImport };
}

module.exports = { resources, resourceView };
