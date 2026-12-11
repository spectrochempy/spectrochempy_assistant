const { WebContentsView, shell } = require('electron');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const linksFile = fs.existsSync(path.join(__dirname,'help-links.json')) ? path.join(__dirname,'help-links.json') : path.join(__dirname,'../src/scpy_installer/assets/help-links.json');
const helpLinks = JSON.parse(fs.readFileSync(linksFile,'utf8'));
const helpFile = fs.existsSync(path.join(__dirname,'assistant-help.html')) ? path.join(__dirname,'assistant-help.html') : path.join(__dirname,'../src/scpy_installer/assets/assistant-help.html');
const whatsNewFile = fs.existsSync(path.join(__dirname,'assistant-whatsnew.html')) ? path.join(__dirname,'assistant-whatsnew.html') : path.join(__dirname,'../src/scpy_installer/assets/assistant-whatsnew.html');

const resources = Object.freeze({
  ...Object.fromEntries(helpLinks.flatMap(group => group.links.map(link => [link.id,{title:link.label,url:link.url}]))),
  nmr: {title:'SpectroChemPy NMR documentation',url:'https://nmr.spectrochempy.fr/'},
  assistant: {title:'SpectroChemPy Assistant user guide',url:pathToFileURL(helpFile).href},
  whatsnew: {title:"What's new",url:pathToFileURL(whatsNewFile).href},
  gallery: { title: 'Gallery examples', url: 'https://www.spectrochempy.fr/latest/gettingstarted/examples/index.html' },
  documentation: { title: 'Documentation', url: 'https://www.spectrochempy.fr/' },
  github: { title: 'GitHub', url: 'https://github.com/spectrochempy/spectrochempy' },
  issues: { title: 'Report an issue', url: 'https://github.com/spectrochempy/spectrochempy/issues' },
});

const toolbarHeight = 58;
const restrictedSessions = new WeakSet();

const docsOrigin = new URL(resources.documentation.url).origin;
const nmrDocsOrigin = 'https://nmr.spectrochempy.fr';
const docsOrigins = new Set([docsOrigin, nmrDocsOrigin]);
const coreGallery = /^(\/(?:en\/)?[a-zA-Z0-9._-]+)\/gettingstarted\/examples\/gallery\/.+\/([a-zA-Z0-9_-]+)\.html$/;
const nmrGallery = /^(\/(?:projects\/nmr\/)?[a-zA-Z0-9._-]+)\/examples\/gallery\/.+\/([a-zA-Z0-9_-]+)\.html$/;
const maxNotebookBytes = 2 * 1024 * 1024;

async function downloadNotebook(session, url) {
  const response = await session.fetch(url, { redirect: 'error', signal: AbortSignal.timeout(15000) });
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

  function close(notify = true, resumeDialog = false) {
    if (!current) return;
    const { view } = current;
    current = undefined;
    if (!win.isDestroyed()) {
      win.contentView.removeChildView(view);
      if (notify) win.webContents.send('scpy:resource-view', null, resumeDialog);
    }
    if (!view.webContents.isDestroyed()) view.webContents.close();
  }

  function open(resource) {
    close(false);
    const origin = new URL(resource.url).origin;
    const allowedOrigins = docsOrigins.has(origin) ? docsOrigins : new Set([origin]);
    const allowed = value => {
      try {
        const url = new URL(value);
        if (resource === resources.assistant || resource === resources.whatsnew) {
          const help = new URL(resource.url);
          const included = url.protocol === 'file:' && url.pathname === help.pathname && url.host === help.host && !url.search;
          return !url.username && !url.password && (included || docsOrigins.has(url.origin));
        }
        return allowedOrigins.has(url.origin) && !url.username && !url.password;
      } catch {
        return false;
      }
    };
    const view = new WebContentsView({
      webPreferences: {
        partition: resource === resources.assistant || resource === resources.whatsnew ? 'scpy-help' : 'scpy-resources-' + new URL(origin).hostname,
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
      if (!docsOrigins.has(page.origin)) return;
      const match = coreGallery.exec(page.pathname) || nmrGallery.exec(page.pathname);
      if (!match || match[2] === 'index') return;
      const [, prefix, stem] = match;
      const downloadBase = prefix + '/_downloads/';
      const found = await contents.executeJavaScriptInIsolatedWorld(1001, [{
        code: `Array.from(document.querySelectorAll('a[href]'), link => link.href)
          .filter(href => href.endsWith('.ipynb')).slice(0, 40)`,
      }]).catch(() => []);
      if (current !== entry || visit !== scan || contents.getURL() !== location) return;
      for (const candidate of found) {
        if (!URL.canParse(candidate)) continue;
        const url = new URL(candidate);
        const [hash, name, extra] = url.pathname.slice(downloadBase.length).split('/');
        if (url.origin === page.origin && !url.username && !url.password && !url.search && !url.hash &&
            url.pathname.startsWith(downloadBase) && extra === undefined &&
            /^[a-f0-9]{32}$/.test(hash) && name === stem + '.ipynb') {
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
      const location = contents.getURL();
      if (loaded && allowed(location)) {
        const page = new URL(location);
        const identity = page.origin + page.pathname;
        if (notebook?.page !== identity) notebook = entry.notebook = undefined;
      }
      win.webContents.send('scpy:resource-view', {
        title: resource.title, message, back: contents.navigationHistory.canGoBack(),
        canImport: loaded && Boolean(notebook), fromWorkspaceSetup: Boolean(resource.fromWorkspaceSetup),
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

  function captureImport() {
    const entry = current;
    if (!entry?.notebook) throw new Error('This page has no importable gallery notebook.');
    const { url, page, title } = entry.notebook;
    const session = entry.view.webContents.session;
    return {
      page,
      restorePage() {
        const location = entry.view.webContents;
        if (entry === current && !location.isDestroyed() &&
            location.getURL().split(/[?#]/, 1)[0] !== page) {
          void location.loadURL(page).catch(() => {});
        }
      },
      async download() {
        if (entry !== current) throw new Error('The gallery was closed. Open the example and try again.');
        const notebook = await downloadNotebook(session, url);
        if (entry !== current) throw new Error('The gallery was closed. Open the example and try again.');
        return { notebook, source: page, title };
      },
    };
  }

  return { open, close, layout, navigate, captureImport };
}

module.exports = { resources, resourceView, helpLinks };
