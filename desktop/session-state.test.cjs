const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { EventEmitter } = require('node:events');
const { checkpointFromURL } = require('./session-state.cjs');
const { recoveryForOpen } = require('./session-state.cjs');

for (const status of ['pending','complete','missing','unknown']) test(`recovery probe preserves ownership: ${status}`,async()=>{
  const key='a'.repeat(32);
  const state={recoveries:{'/fixture':key}};
  let saved=0,asked=0;
  const operation=recoveryForOpen('/fixture',state,async(action,root,args)=>{
    assert.equal(action,'recovery-state');assert.equal(root,'/fixture');assert.deepEqual(args,['--recovery',key]);return {status};
  },()=>saved++,async()=>{asked++;return false;});
  if(status==='unknown') {await assert.rejects(operation,/could not be confirmed/);assert.equal(saved,0);}
  else if(status==='complete') {assert.deepEqual(await operation,{key:null});assert.equal(state.recoveries['/fixture'],undefined);assert.equal(saved,1);}
  else if(status==='missing') {assert.deepEqual(await operation,{cancelled:true});assert.equal(asked,1);assert.equal(saved,0);assert.equal(state.recoveries['/fixture'],key);}
  else {assert.deepEqual(await operation,{key});assert.equal(saved,0);assert.equal(asked,0);}
});

test('continuing after unavailable old recovery archives only its reference',async()=>{
  const key='a'.repeat(32);const state={recoveries:{'/fixture':key}};let saved=0;
  assert.deepEqual(await recoveryForOpen('/fixture',state,async()=>({status:'missing'}),()=>saved++,async()=>true),{key:null});
  assert.equal(saved,1);assert.deepEqual(state.unavailableRecoveries,{'/fixture':[key]});
  assert.equal(state.recoveries['/fixture'],undefined);
});
const { withTimeout } = require('./lifecycle.cjs');

test('only the matching loopback neutral page supplies a recovery reference', () => {
  const key = 'x'.repeat(32);
  assert.equal(checkpointFromURL(`http://127.0.0.1:8888/scpy-installer-save/restarting?checkpoint=${key}&token=private`, 8888), key);
  for (const url of [
    `http://example.org:8888/scpy-installer-save/restarting?checkpoint=${key}`,
    `http://127.0.0.1:8889/scpy-installer-save/restarting?checkpoint=${key}`,
    `http://127.0.0.1:8888/lab?checkpoint=${key}`,
    'http://127.0.0.1:8888/scpy-installer-save/restarting?checkpoint=invalid'
  ]) assert.throws(() => checkpointFromURL(url, 8888), /not confirmed/);
});

test('software manager waits for native readiness and prevents duplicate launches', async () => {
  const source = fs.readFileSync(path.join(__dirname, 'main.cjs'), 'utf8');
  const functionSource = source.slice(source.indexOf('async function manageSoftware('), source.indexOf('async function openStudy('));
  const child = new EventEmitter();
  child.stdout = new EventEmitter();
  let launches = 0;
  let refreshed = 0;
  const managers = new Map();
  const context = vm.createContext({
    rootRequired: () => '/fixture', managers,
    fs: {openSync: () => 1, closeSync() {}}, path,
    app: {getPath: () => '/profile'}, controller:{executable:'/python',prefix:['-m','scpy_installer.desktop_backend']}, process:{env:{}},
    spawn: () => { launches++; return child; }, withTimeout,
    win: {isDestroyed: () => false, webContents:{send: () => {refreshed++;}}},
    dialog:{showErrorBox() {}}
  });
  vm.runInContext(functionSource, context);
  let settled = false;
  const opening = vm.runInContext('manageSoftware()', context).then(value => {settled = true; return value;});
  assert.equal(settled, false);
  assert.match(await vm.runInContext('manageSoftware()', context), /already open/);
  assert.equal(launches, 1);
  child.stdout.emit('data', '{"event":');
  assert.equal(settled, false);
  child.stdout.emit('data', '"ready"}\n');
  assert.match(await opening, /opened/);
  child.emit('exit', 0);
  assert.equal(managers.size, 0);
  assert.equal(refreshed, 1);
});


test('Home receives the safe compatibility explanation from the backend', async () => {
  const source = fs.readFileSync(path.join(__dirname, 'main.cjs'), 'utf8');
  const context = vm.createContext({controller:{executable:'/python',prefix:['-m','scpy_installer.desktop_backend']}, process:{env:{}},
    execFile:(_python, _args, _options, callback)=>callback(new Error('exit1'), JSON.stringify({ok:false,error:'Save and close the ordinary browser session, then retry.'}))});
  vm.runInContext(source.slice(source.indexOf('function backend('), source.indexOf('function showHome(')), context);
  await assert.rejects(vm.runInContext('backend("open", "/fixture")', context), /Save and close the ordinary browser session/);
});


test('quit after JupyterLab shutdown needs neither renderer nor save dialog', async () => {
  const source = fs.readFileSync(path.join(__dirname, 'main.cjs'), 'utf8');
  let home = 0;
  const context = vm.createContext({sessions:new Map([['/fixture',{}]]),
    backend:async action=>{assert.equal(action,'session-state');return {running:false};},
    showHome:()=>{home++;},dialog:{showMessageBox:()=>assert.fail('stopped server cannot save')},win:{}});
  vm.runInContext(source.slice(source.indexOf('async function stopRoots('), source.indexOf('function register(')), context);
  assert.equal(await vm.runInContext('stopRoots(["/fixture"])',context),true);
  assert.equal(home,1);
});


for (const scenario of ['during-dialog','during-capture','unreachable-renderer']) test(`quit state recheck: ${scenario}`, async () => {
  const source = fs.readFileSync(path.join(__dirname, 'main.cjs'), 'utf8');
  const replies = scenario === 'during-dialog' ? [true,false] : scenario === 'during-capture' ? [true,true,false] : [true,true,true];
  let captured = 0;
  const lab={view:{webContents:{executeJavaScript:()=>{captured++;throw new Error('renderer unavailable');}}}};
  const context = vm.createContext({sessions:new Map([['/fixture',lab]]),state:{chatDocuments:{}},failedLoads:new Set(),withTimeout,
    backend:async action=>{assert.equal(action,'session-state');return {running:replies.shift()};},
    showHome:()=>{},dialog:{showMessageBox:async()=>({response:0})},win:{}});
  vm.runInContext(source.slice(source.indexOf('async function stopRoots('), source.indexOf('function register(')), context);
  const operation=vm.runInContext('stopRoots(["/fixture"])',context);
  if(scenario==='unreachable-renderer') await assert.rejects(operation,/renderer unavailable/);
  else assert.equal(await operation,true);
  assert.equal(captured,scenario==='during-dialog'?0:1);
  assert.equal(replies.length,0);
});
