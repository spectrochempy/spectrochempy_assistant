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
  else {assert.deepEqual(await operation,{key:null});assert.equal(saved,1);assert.equal(asked,0);assert.deepEqual(state.archivedRecoveries,{'/fixture':[key]});assert.equal(state.recoveries['/fixture'],undefined);}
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


test('quit rechecks whether the workspace stopped during confirmation', async () => {
  const source = fs.readFileSync(path.join(__dirname, 'main.cjs'), 'utf8');
  const calls = [];
  const replies = [true, false];
  const context = vm.createContext({
    backend: async action => {calls.push(action); return {running: replies.shift()};},
    dialog:{showMessageBox:async()=>({response:0})}, win:{}, showHome(){},
    sessions:new Map(), state:{},
  });
  vm.runInContext(source.slice(source.indexOf('async function stopRoots('), source.indexOf('function forgetAgentStudies(')), context);
  assert.equal(await vm.runInContext("stopRoots(['/workspace'])", context), true);
  assert.deepEqual(calls, ['session-state','session-state']);
});

test('guarded stop records the notebook selected from inside Lab', async () => {
  const root = '/fixture';
  const source = fs.readFileSync(path.join(__dirname, 'main.cjs'), 'utf8');
  const state = {lastStudies: {[root]:'first'}, recoveries:{}, archivedRecoveries:{[root]:['a'.repeat(32)]}};
  const lab = {view:{webContents:{
    executeJavaScript: async () => ['studies', 'second'],
    getURL: () => `http://127.0.0.1:8888/scpy-installer-save/restarting?checkpoint=${'b'.repeat(32)}`,
    session: {cookies:{flushStore:async()=>{}}, flushStorageData:async()=>{}},
  }}};
  const context = vm.createContext({
    sessions:new Map([[root,lab]]), failedLoads:new Set(), state:{...state,ports:{[root]:8888}},
    agentGrants:new Map(), agentStudies:new Map(), withTimeout, checkpointFromURL,
    saveState(){}, showHome(){}, win:{}, dialog:{showMessageBox:async()=>({response:0})},
    backend: async action => action === 'session-state' ? {running:true} : {had_server:true},
  });
  vm.runInContext(source.slice(source.indexOf('async function stopRoots('), source.indexOf('function register(')), context);
  assert.equal(await vm.runInContext('stopRoots(["/fixture"])', context), true);
  assert.equal(state.lastStudies[root], 'second');
  assert.equal(state.recoveries[root], 'b'.repeat(32));
  assert.deepEqual(state.archivedRecoveries[root], ['a'.repeat(32)]);
});

test('only explicit quit can authorize discarding unsaved Desktop documents',async()=>{
  const source=fs.readFileSync(path.join(__dirname,'main.cjs'),'utf8');
  const stops=[];
  let response=2;
  let armed=false;
  const contents={executeJavaScript:async code=>code.includes('scpyDesktopDiscard')?armed:null,
    session:{cookies:{flushStore(){}},flushStorageData(){}}};
  const context=vm.createContext({
    win:{},dialog:{showMessageBox:async(_win,options)=>{
      assert.equal(options.buttons[options.defaultId],'Cancel');
      assert.equal(options.buttons[options.cancelId],'Cancel');
      return {response};
    }},
    backend:async(action,root,args)=>{
      if (action==='session-state') return {running:true};
      stops.push([...args]);
      return {had_server:false};
    },
    sessions:new Map([['root',{view:{webContents:contents}}]]),failedLoads:new Set(),
    crypto:{randomUUID:()=> 'quit-token'},withTimeout:p=>p,showHome(){},saveState(){},forgetAgentStudies(){}
  });
  vm.runInContext(source.slice(source.indexOf('async function stopRoots('),source.indexOf('function forgetAgentStudies(')),context);
  const close=()=>vm.runInContext("stopRoots(['root'],true,true)",context);
  assert.equal(await close(),false);
  response=1;
  await assert.rejects(close(),/Wait for the study/);
  assert.deepEqual(stops,[]);
  armed=true;
  await close();
  await vm.runInContext("stopRoots(['root'])",context);
  response=0;
  await close();
  assert.deepEqual(stops,[['--mode','manual','--discard-token','quit-token'],['--mode','manual'],['--mode','save']]);
});
