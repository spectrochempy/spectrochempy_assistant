const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const test = require('node:test');

test('gallery import keeps the clicked notebook across later navigation', async () => {
  const viewStates = [];
  const downloaded = [];
  const docs = 'https://www.spectrochempy.fr/latest';
  const page = name => docs + '/gettingstarted/examples/gallery/importer/' + name + '.html';
  const download = name => docs + '/_downloads/0123456789abcdef0123456789abcdef/' + name + '.ipynb';
  let contents;
  class MockView {
    constructor() {
      contents = this.webContents = new EventEmitter();
      Object.assign(contents, {
        getURL: () => contents.url,
        getTitle: () => contents.title,
        setWindowOpenHandler() {},
        isDestroyed: () => false,
        close() {},
        navigationHistory: { canGoBack: () => true },
        loadURL: async url => { contents.url = url; },
        executeJavaScriptInIsolatedWorld: async () => contents.links,
        session: {
          setPermissionRequestHandler() {},
          setPermissionCheckHandler() {},
          on() {},
          async fetch(url) {
            downloaded.push(url);
            return new Response(JSON.stringify({ nbformat: 4, cells: [] }));
          },
        },
      });
    }
    setVisible() {}
    setBounds() {}
  }
  const module = { exports: {} };
  const code = fs.readFileSync(path.join(__dirname, 'resources.cjs'), 'utf8');
  vm.runInNewContext(code, {
    module, URL, AbortSignal, Buffer,
    require: () => ({ WebContentsView: MockView }),
  });
  const resources = module.exports.resourceView({
    isDestroyed: () => false,
    getContentSize: () => [800, 600],
    contentView: { addChildView() {}, removeChildView() {} },
    webContents: { send: (_event, state) => viewStates.push(state) },
  });
  resources.open({ title: 'Gallery', url: page('plot_first') });
  async function visit(name) {
    contents.emit('did-start-loading');
    contents.url = page(name);
    contents.title = name;
    contents.links = [download(name)];
    contents.emit('did-finish-load');
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(viewStates.at(-1).canImport, true);
  }

  await visit('plot_first');
  const firstImport = resources.captureImport();
  await visit('plot_second');
  const imported = await firstImport.download();
  assert.equal(imported.source, page('plot_first'));
  assert.equal(imported.title, 'plot_first');
  assert.deepEqual(downloaded, [download('plot_first')]);

  const closedImport = resources.captureImport();
  resources.close();
  await assert.rejects(closedImport.download, /gallery was closed/i);
});
