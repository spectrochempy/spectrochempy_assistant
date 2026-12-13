const {bindNotebook, coordinateNotebookSaves} = require('./live-notebook.cjs');
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { loadLab, withTimeout } = require('./lifecycle.cjs');

test('a stalled load expires and removes listeners so another attempt can finish', async () => {
  const contents = new EventEmitter();
  let attempts = 0;
  const lab = { view: { webContents: contents }, load: () => { attempts++; } };
  await assert.rejects(loadLab(lab, 10), /too long/);
  assert.equal(contents.listenerCount('did-fail-load'), 0);
  assert.equal(contents.listenerCount('did-finish-load'), 0);
  const retry = loadLab(lab, 1000);
  contents.emit('did-finish-load');
  await retry;
  assert.equal(attempts, 2);
});

test('a failed main frame rejects while subresource and redirect aborts do not', async () => {
  const contents = new EventEmitter();
  const lab = { view: { webContents: contents }, load: () => {} };
  const first = loadLab(lab, 1000);
  contents.emit('did-fail-load', {}, -105, '', '', false);
  contents.emit('did-fail-load', {}, -3, '', '', true);
  contents.emit('did-finish-load');
  await first;
  const second = loadLab(lab, 1000);
  contents.emit('did-fail-load', {}, -105, '', '', true);
  await assert.rejects(second, /Select the study to retry/);
  assert.equal(contents.listenerCount('did-fail-load'), 0);
});

test('Home keeps software recovery available for a recognized failed workspace', async () => {
  const elements = new Map();
  const element = id => {
    if (!elements.has(id)) elements.set(id, { disabled: false, textContent: '', replaceChildren() {}, append() {}, addEventListener() {} });
    return elements.get(id);
  };
  const document = { getElementById: element, querySelectorAll: () => [], createElement: element, documentElement: { dataset: {} } };
  const window = { assistant: { status: async () => ({ root: '/fixture', status: 'failed' }), onHome() {} } };
  const context = vm.createContext({ document, window, matchMedia: () => ({ matches: false, addEventListener() {} }) });
  vm.runInContext(fs.readFileSync(path.join(__dirname, 'home.js'), 'utf8'), context);
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('manage').disabled, false);
  assert.equal(element('create').disabled, true);
  assert.equal(element('stop').disabled, true);
  assert.match(element('versions').textContent, /failed.*Manage software/);
});

test('Home refreshes the selected workspace after a study opens successfully', async () => {
  const elements = new Map();
  const element = id => {
    if (!elements.has(id)) elements.set(id, {
      dataset: {}, disabled: false, textContent: '', replaceChildren() {}, append() {}, addEventListener() {}, close() {},
    });
    return elements.get(id);
  };
  const document = { getElementById: element, querySelectorAll: () => [], createElement: element, documentElement: { dataset: {} } };
  let created = false;
  const assistant = {
    status: async () => created ? {
      root: '/new-workspace', status: 'ready', studies: [{ name: 'new-study', title: 'New study' }],
    } : {},
    createStudy: async () => {
      created = true;
      return { study: 'new-study', message: '' };
    },
    onHome() {},
  };
  const context = vm.createContext({ document, window: { assistant }, matchMedia: () => ({ matches: false, addEventListener() {} }) });
  vm.runInContext(fs.readFileSync(path.join(__dirname, 'home.js'), 'utf8'), context);
  await new Promise(resolve => setImmediate(resolve));
  element('new-study').onsubmit({ preventDefault() {}, currentTarget: { dataset: { mode: 'gallery' } } });
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('workspace').textContent, '/new-workspace');
  assert.equal(element('start-study').disabled, false);
});

for (const barrier of ['app', 'assistant']) test(`openStudy bounds ${barrier} readiness and ignores stale completion`, async () => {
  let now = 0;
  let shown = 0;
  let returnedHome = 0;
  let documentsOpened = 0;
  let resolveStale;
  const stale = new Promise(resolve => { resolveStale = resolve; });
  const renderer = vm.createContext({ window: { jupyterapp: {
    restored: barrier === 'app' ? stale : Promise.resolve(),
    shell: { activateById() {}, widgets: () => [] },
    commands: { hasCommand: () => true, execute: async command => { if (command === 'scpy-assistant:ready') {if (barrier === 'assistant') await stale; return;} documentsOpened++; return { context: { ready: Promise.resolve() } }; } }
  } }, Date: { now: () => now } });
  const lab = { view: { webContents: { executeJavaScript: source => Promise.resolve(vm.runInContext(source, renderer)) } } };
  const main = fs.readFileSync(path.join(__dirname, 'main.cjs'), 'utf8');
  const source = main.slice(main.indexOf('async function openStudy('), main.indexOf('async function stopRoots('));
  const context = vm.createContext({
    navigation: 0, bindNotebook, coordinateNotebookSaves,
    crypto: require('node:crypto'),
    URL,
    rootRequired: () => '/fixture',
    backend: async () => ({ url: 'http://127.0.0.1:9123/lab', port: 9123, notebook: 'studies/example/example.ipynb' }),
    state: { ports: {}, lastStudies: {}, recentStudies: {}, recoveries: {}, chatDocuments: {} },
    saveState() {},
    sessions: new Map([['/fixture', lab]]),
    failedLoads: new Set(),
    Date: { now: () => now },
    withTimeout: (operation, timeout, message) => withTimeout(operation, 10, message).catch(error => { now += timeout; throw error; }),
    setTimeout: (callback, delay) => { now += delay; setImmediate(callback); },
    showHome: () => { returnedHome++; },
    showLab: () => { shown++; }
  });
  vm.runInContext(source, context);
  await assert.rejects(vm.runInContext('openStudy("example")', context), /did not finish/);
  assert.equal(returnedHome, 1);
  assert.equal(shown, 1);
  renderer.window.jupyterapp.restored = Promise.resolve();
  renderer.window.jupyterapp.commands.execute = async command => {if (command === 'scpy-assistant:ready') return; documentsOpened++; return {context:{ready:Promise.resolve()}};};
  assert.equal(await vm.runInContext('openStudy("example")', context), '');
  assert.equal(shown, 2);
  assert.equal(documentsOpened, 1);
  resolveStale();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(shown, 2);
  assert.equal(documentsOpened, 1);
});

test('openStudy refreshes a failed view connection after server token replacement', async () => {
  const contents = new EventEmitter();
  contents.executeJavaScript = async () => true;
  let userAgent = 'Electron fixture';
  contents.getUserAgent = () => userAgent;
  contents.setUserAgent = value => { userAgent = value; };
  const loadedTokens = [];
  class FakeLabView {
    constructor(options) { this.config = options.sessionConfig; this.view = { webContents: contents }; }
    load() {
      loadedTokens.push(this.config.url.searchParams.get('token'));
      if (loadedTokens.length === 1) contents.emit('did-fail-load', {}, -105, '', '', true);
      else contents.emit('did-finish-load');
    }
  }
  let attempts = 0;
  const main = fs.readFileSync(path.join(__dirname, 'main.cjs'), 'utf8');
  const source = main.slice(main.indexOf('async function openStudy('), main.indexOf('async function stopRoots('));
  const context = vm.createContext({
    navigation: 0, bindNotebook, coordinateNotebookSaves, crypto: require('node:crypto'), URL, path, upstream: '/pinned', win: {},
    rootRequired: () => '/fixture',
    backend: async () => ({ url: `http://127.0.0.1:9123/lab?token=token${++attempts}`, port: 9123, notebook: 'studies/example/example.ipynb' }),
    state: { ports: {}, lastStudies: {}, recentStudies: {}, recoveries: {}, chatDocuments: {} }, saveState() {}, sessions: new Map(), sessionConfigs: new Map(), failedLoads: new Set(),
    require: module => module.includes('labview') ? { LabView: FakeLabView } : { SessionConfig: { createRemote: url => ({ url: new URL(url) }) } },
    installDesktopNavigation: require('./lab-navigation.cjs').installDesktopNavigation,
    loadLab, metadataBackend: async () => ({studies: []}), withTimeout, setTimeout, showHome() {}, showLab() {}
  });
  vm.runInContext(source, context);
  await assert.rejects(vm.runInContext('openStudy("example")', context), /failed to load/);
  assert.equal(await vm.runInContext('openStudy("example")', context), '');
  assert.deepEqual(loadedTokens, ['token1', 'token2']);
  assert.equal(userAgent, 'Electron fixture SpectroChemPyAssistantDesktop/1');
  assert.equal(context.sessions.size, 1);
  const retained = context.sessions.get('/fixture');
  context.active = retained; context.busy = true;
  let returnedHome = 0; context.showHome = () => returnedHome++;
  contents.getURL = () => 'http://127.0.0.1:9123/lab/tree/studies/example/example.ipynb';
  let prevented = false;
  contents.emit('will-navigate', {url:'http://127.0.0.1:9123/scpy-assistant/desktop/home',preventDefault(){prevented=true;}});
  assert.equal(prevented,true); assert.equal(returnedHome,1);
  assert.equal(context.sessions.get('/fixture'), retained);
  assert.equal(loadedTokens.length,2);
});


for (const fails of [false, true]) test(`menu startup blocks overlapping operations and quit, then releases after ${fails ? 'failure' : 'success'}`, async () => {
  const source = fs.readFileSync(path.join(__dirname, 'main.cjs'), 'utf8');
  const handlers = {};
  let errors = 0;
  let home = 0;
  const context = vm.createContext({busy:false, allowClose:false, sessions:new Map(), state:{}, saveState(){},
    win:{getNormalBounds:()=>({x:10,y:20,width:1000,height:750}),on:(name, callback)=>{handlers[name]=callback;}, isDestroyed:()=>false, close:()=>handlers.close({preventDefault(){}})},
    app:{on:(name, callback)=>{handlers[name]=callback;}},
    resumeGallerySetup:()=>false, showHome:()=>{home++;},
    dialog:{showErrorBox:()=>{errors++;}}});
  vm.runInContext(source.slice(source.indexOf("  win.on('close'"), source.indexOf("  register('scpy:status'")), context);
  vm.runInContext(source.slice(source.indexOf('  const invoke ='), source.indexOf('  Menu.setApplicationMenu')), context);
  vm.runInContext(source.slice(source.indexOf("app.on('before-quit'")), context);
  let resolve;
  let reject;
  context.pending = new Promise((ok, fail)=>{resolve=ok;reject=fail;});
  const operation = vm.runInContext('invoke(()=>pending)', context);
  assert.equal(context.busy, true);
  assert.equal(vm.runInContext('invoke(()=>{throw Error("overlap")})', context), undefined);
  vm.runInContext('goHome()', context);
  assert.equal(home, 1);
  assert.equal(context.busy, true);
  for (const name of ['close', 'before-quit']) {
    let prevented = false;
    handlers[name]({preventDefault:()=>{prevented=true;}});
    assert.equal(prevented, true);
  }
  if (fails) reject(new Error('fixture startup failed')); else resolve();
  await operation;
  assert.equal(context.busy, false);
  assert.equal(errors, Number(fails));
  await vm.runInContext('invoke(()=>Promise.resolve())', context);
  assert.equal(context.busy, false);
});

test('Jupyternaut settings reuse the retained Lab without creating or changing the study', async () => {
  const commands=[];
  const renderer=vm.createContext({window:{jupyterapp:{restored:Promise.resolve(),shell:{activateById(){}},commands:{
    hasCommand:()=>true,execute:async id=>{commands.push(id);}
  }}}});
  const lab={view:{webContents:{executeJavaScript:code=>Promise.resolve(vm.runInContext(code,renderer))}}};
  let backendAction;
  const context=vm.createContext({navigation:0,bindNotebook,coordinateNotebookSaves,crypto:require('node:crypto'),URL,
    rootRequired:()=>'/fixture',backend:async action=>{backendAction=action;return {url:'http://127.0.0.1:9123/lab',port:9123};},
    state:{ports:{},lastStudies:{'/fixture':'existing'},recentStudies:{},recoveries:{},chatDocuments:{}},saveState(){},
    sessions:new Map([['/fixture',lab]]),failedLoads:new Set(),withTimeout,setTimeout,showHome(){},showLab(){}
  });
  const main=fs.readFileSync(path.join(__dirname,'main.cjs'),'utf8');
  vm.runInContext(main.slice(main.indexOf('async function openStudy('),main.indexOf('async function stopRoots(')),context);
  assert.equal(await vm.runInContext('openStudy(null,true)',context),'');
  assert.equal(backendAction,'open-lab');
  assert.deepEqual(commands,['scpy-assistant:ready','@jupyter-ai/jupyternaut:open-settings']);
  assert.equal(context.state.lastStudies['/fixture'],'existing');
  assert.deepEqual(Object.keys(context.state.recentStudies),[]);
});
