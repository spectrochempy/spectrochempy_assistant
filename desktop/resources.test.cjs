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
    module, URL, AbortSignal, Buffer, __dirname,
    require: name => name == 'electron' ? ({ WebContentsView: MockView }) : require(name),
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

for (const resource of ['assistant','whatsnew']) test(`included ${resource} works without a workspace and cannot navigate to other local files`, () => {
  let contents;
  class MockView {
    constructor(options) {
      assert.equal(options.webPreferences.nodeIntegration,false);
      assert.equal(options.webPreferences.sandbox,true);
      this.webContents=contents=new EventEmitter();
      Object.assign(contents,{
        url:'',loadURL:async url=>{contents.url=url;}, getURL:()=>contents.url,
        getTitle:()=>'Assistant help',isDestroyed:()=>false,close(){},
        setWindowOpenHandler() {}, navigationHistory:{canGoBack:()=>false},
        session:{setPermissionRequestHandler(){},setPermissionCheckHandler(){},on(){}},
      });
    }
    setVisible() {} setBounds() {}
  }
  const module={exports:{}};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,'resources.cjs'),'utf8'),{
    module,URL,AbortSignal,Buffer,__dirname,
    require:name=>name==='electron'?{WebContentsView:MockView}:require(name),
  });
  const {resources,resourceView}=module.exports;
  const view=resourceView({isDestroyed:()=>false,getContentSize:()=>[800,600],
    contentView:{addChildView(){},removeChildView(){}},webContents:{send(){}}});
  view.open(resources[resource]);
  assert.equal(new URL(contents.url).protocol,'file:');
  for (const [url,blocked] of [
    [resources[resource].url+'#find-help',false],
    ['file:///tmp/private-measurement.txt',true],
    [resources[resource].url+'?file=private',true],
    [resources[resource === 'assistant' ? 'whatsnew' : 'assistant'].url,true],
    ['https://www.spectrochempy.fr/',false],
    ['https://example.com/',true],
    ['javascript:alert(1)',true],
  ]) {
    let prevented=false;
    contents.emit('will-navigate',{url,preventDefault(){prevented=true;}});
    assert.equal(prevented,blocked,url);
  }
});
