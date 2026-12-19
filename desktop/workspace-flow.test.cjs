const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const main=fs.readFileSync(path.join(__dirname,'main.cjs'),'utf8');

for(const running of [false,true])test(`Stop JupyterLab reports ${running?'stopped':'already stopped'} without clearing the result`,async()=>{
 let handler;let stopCalled=false;
 const context=vm.createContext({rootRequired:()=>'/selected',backend:async()=>({running}),register:(_name,fn)=>{handler=fn;},
  stopRoots:async(roots,refresh)=>{assert.deepEqual([...roots],['/selected']);assert.equal(refresh,false);stopCalled=true;return true;}});
 vm.runInContext(main.slice(main.indexOf("  register('scpy:stop-workspace'"),main.indexOf('  const invoke =')),context);
 const message=await handler();assert.match(message,running?/JupyterLab stopped/:/already stopped/);assert.equal(stopCalled,running);
});

test('a completed managed stop can suppress the duplicate Home refresh while preserving save choice',async()=>{
 const calls=[];const shown=[];
 const context=vm.createContext({backend:async(action,root,args)=>{calls.push({action,args});return action==='session-state'?{running:true}:{had_server:false};},
  dialog:{showMessageBox:async()=>({response:1})},win:{},sessions:new Map(),agentGrants:new Map(),agentStudies:new Map([['handle',{root:'/selected'}]]),state:{chatDocuments:{}},showHome:refresh=>shown.push(refresh)});
 vm.runInContext(main.slice(main.indexOf('async function stopRoots('),main.indexOf('function register(')),context);
 assert.equal(await vm.runInContext('stopRoots(["/selected"],false)',context),true);
 assert.deepEqual([...calls.find(row=>row.action==='stop').args],['--mode','manual']);assert.deepEqual(shown,[false]);assert.equal(context.agentStudies.size,0);
});

test('Workspaces action remains available and offers creation in an already selected workspace',async()=>{
 const nodes=new Map();const get=id=>{if(!nodes.has(id))nodes.set(id,{dataset:{},hidden:false,disabled:false,textContent:'',replaceChildren(){},append(){},addEventListener(){},showModal(){this.open=true;},close(){this.open=false;}});return nodes.get(id);};
 const document={getElementById:get,querySelectorAll:()=>[],createElement:get,documentElement:{dataset:{}}};
 let mode;
 const window={assistant:{status:async()=>({root:'/selected',status:'ready'}),onHome(){}},openNewWorkspace:value=>{mode=value;}};
 const context=vm.createContext({document,window,matchMedia:()=>({matches:false,addEventListener(){}})});
 vm.runInContext(fs.readFileSync(path.join(__dirname,'home.js'),'utf8'),context);await new Promise(resolve=>setImmediate(resolve));
 assert.equal(get('new-workspace').hidden,false);assert.equal(get('copy-workspace').disabled,false);
 get('choose').onclick();assert.equal(get('workspace-choice').open,true);
 get('copy-workspace').onclick();assert.equal(mode,'current');assert.equal(get('workspace-choice').open,false);
});
test('a queued Home refresh does not erase the completed stop message',async()=>{
 const nodes=new Map();const get=id=>{if(!nodes.has(id))nodes.set(id,{dataset:{},hidden:false,disabled:false,textContent:'',replaceChildren(){},append(){},addEventListener(){}});return nodes.get(id);};
 const document={getElementById:get,querySelectorAll:()=>[],createElement:get,documentElement:{dataset:{}}};
 let onHome,resolveStop;
 const pending=new Promise(resolve=>{resolveStop=resolve;});
 const window={assistant:{status:async()=>({root:'/selected',status:'ready'}),stopWorkspace:()=>pending,onHome:cb=>{onHome=cb;}}};
 const context=vm.createContext({document,window,queueMicrotask,matchMedia:()=>({matches:false,addEventListener(){}})});
 vm.runInContext(fs.readFileSync(path.join(__dirname,'home.js'),'utf8'),context);await new Promise(resolve=>setImmediate(resolve));
 const stop=get('stop').onclick();onHome();resolveStop('JupyterLab stopped. The workspace remains selected.');
 await stop;await new Promise(resolve=>setImmediate(resolve));
 assert.match(get('status').textContent,/JupyterLab stopped/);
});

test('external study opening waits for Home startup before locking the workspace', async () => {
  let startupComplete;
  const startup = new Promise(resolve => {startupComplete = resolve;});
  let opened = false;
  const context = vm.createContext({
    state:{agentConnectionEnabled:true, root:'/selected'},
    rootRequired:()=>'/selected', win:{isDestroyed:()=>false,webContents:{send(){}}},
    homeStartup:startup, busy:false, active:{}, navigation:0, setTimeout,
    withTimeout:(operation, timeout)=>{
      assert.ok(timeout >= 120000);
      return operation;
    },
    metadataBackend:async action => action === 'agent-studies'
      ? {studies:[{name:'first',title:'First'}]}
      : {study_id:'id',study:'studies/first',notebook:'studies/first/first.ipynb'},
    openStudy:async()=>{opened=true;return '';}, sessions:new Map([['/selected',{}]]),
    agentStudies:new Map(), crypto:require('node:crypto'),
  });
  vm.runInContext(main.slice(main.indexOf('async function dispatchAgent('),main.indexOf('function register(')),context);
  const pending = vm.runInContext("dispatchAgent({action:'open_study',study:'first'})",context);
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(opened,false);
  assert.equal(context.busy,false);
  context.busy = true;
  startupComplete();
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(opened,false);
  context.busy = false;
  assert.equal((await pending).study,'studies/first');
  assert.equal(opened,true);
});

test('workspace selection releases the Desktop lock without invoking an installer',async()=>{
  const handlers = {};
  const frame = {url:'file:///home.html'};
  const home = {mainFrame:frame};
  const context = vm.createContext({
    busy:false, homeURL:frame.url, win:{webContents:home}, ipcMain:{handle:(name, fn)=>{handlers[name]=fn;}},
    pickWorkspace:async()=>({root:'/new-workspace'}), selectWorkspace:root=>{context.root=root;},
    settingsAction:()=>assert.fail('workspace selection must never apply a software change')
  });
  vm.runInContext(main.slice(main.indexOf('function register('),main.indexOf('app.whenReady()')),context);
  vm.runInContext(main.slice(main.indexOf("  register('scpy:choose-workspace'"),main.indexOf("  register('scpy:open-study'")),context);
  await handlers['scpy:choose-workspace']({sender:home,senderFrame:frame});
  assert.equal(context.root,'/new-workspace');
  assert.equal(context.busy,false);
});

test('Home accepts study clicks before inventory completes and ignores stale versions',async()=>{
  const elements=new Map();
  const get=id=>{
    if(!elements.has(id))elements.set(id,{textContent:'',disabled:false,append(){},replaceChildren(){},addEventListener(){}});
    return elements.get(id);
  };
  const document={documentElement:{dataset:{}},getElementById:get,querySelectorAll:()=>[],createElement:get};
  const pending=[];
  let root='/first',interactive=false,opened;
  const window={assistant:{status:async()=>({root,status:'ready',studies:[{name:'a',title:'A'}]}),
    homeReady:()=>{interactive=true;},inventory:()=>new Promise(resolve=>pending.push(resolve)),
    openStudy:async name=>{opened=name;},onHome(){},settings:()=>assert.fail('no startup install')}};
  vm.runInContext(fs.readFileSync(path.join(__dirname,'home.js'),'utf8'),
    vm.createContext({document,window,matchMedia:()=>({addEventListener(){}})}));
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(interactive,true);
  await get('button').onclick();
  assert.equal(opened,'a');
  root='/second';
  await get('refresh').onclick();
  pending[1]({versions:[{name:'new',version:'2'}]});
  pending[0]({versions:[{name:'old',version:'1'}]});
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(get('versions').textContent,'new 2');
});

for (const stage of ['startup','lookup','notebook']) test(`Home during agent ${stage} leaves the notebook open in the background`, async () => {
  const handlers = {};
  const frame = {url:'file:///home.html'};
  const refreshes = [];
  const home = {mainFrame:frame,send:(...args)=>refreshes.push(args)};
  const lab = {};
  let finishStartup;
  const startup = stage === 'startup' ? new Promise(resolve=>{finishStartup=resolve;}) : Promise.resolve();
  const context = vm.createContext({
    busy:false, homeURL:frame.url, win:{webContents:home,isDestroyed:()=>false},
    ipcMain:{handle:(name, fn)=>{handlers[name]=fn;}},
    state:{agentConnectionEnabled:true, root:'/selected',lastStudies:{},recentStudies:{}},
    rootRequired:()=>'/selected', homeStartup:startup, active:lab, navigation:0, setTimeout,
    withTimeout:require('./lifecycle.cjs').withTimeout, crypto:require('node:crypto'), path,
    app:{isPackaged:stage === 'startup',getVersion:()=> '1.2.3-beta.4'}, nativeTheme:{themeSource:'system'}, sessions:new Map([['/selected',lab]]), agentStudies:new Map(),
    backend:async()=>({root:'/selected',studies:[]}),
    metadataBackend:async action => {
      if (action !== 'agent-studies') return {study_id:'id',study:'studies/first',notebook:'studies/first/first.ipynb'};
      if (stage === 'lookup') await new Promise(resolve=>{context.finishLookup=resolve;});
      return {studies:[{name:'first',title:'First'}]};
    },
    openStudy:(_name,{requestedNavigation})=>{
      assert.equal(requestedNavigation,0);
      return new Promise(resolve=>{context.finishOpen=resolve;});
    },
  });
  vm.runInContext(main.slice(main.indexOf('async function dispatchAgent('),main.indexOf('app.whenReady()')),context);
  vm.runInContext(main.slice(main.indexOf("  register('scpy:status'"),main.indexOf("  register('scpy:theme'")),context);
  const pending = vm.runInContext("dispatchAgent({action:'open_study',study:'first'})",context);
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(context.busy,stage !== 'startup');
  context.navigation++;
  context.active = undefined;
  const status = await handlers['scpy:status']({sender:home,senderFrame:frame});
  assert.equal(status.workspaceName,'selected');
  assert.equal(status.appVersion,'1.2.3-beta.4');
  assert.equal(status.isDev,stage !== 'startup');
  if (stage !== 'notebook') {
    if (stage === 'startup') finishStartup();
    else context.finishLookup();
    await new Promise(resolve=>setImmediate(resolve));
  }
  context.finishOpen('');
  assert.ok((await pending).study_handle);
  assert.deepEqual(refreshes,[['scpy:refresh',true]]);
});

test('a second agent open waits while the first study is still starting', async () => {
  let timer;
  let now = 0;
  let finishFirst;
  const context = vm.createContext({
    state:{agentConnectionEnabled:true,root:'/selected'}, rootRequired:()=>'/selected',
    win:{isDestroyed:()=>false}, active:{}, homeStartup:Promise.resolve(), busy:false,navigation:0,
    Date:{now:()=>now}, setTimeout:fn=>{timer=fn;},
    withTimeout:require('./lifecycle.cjs').withTimeout, crypto:require('node:crypto'),
    agentStudies:new Map(), sessions:new Map([['/selected',{}]]),
    metadataBackend:async(action,_root,args)=>{
      if (action === 'agent-studies') return {studies:[{name:'a',title:'A'},{name:'b',title:'B'}]};
      assert.equal(action,'agent-study');
      return {study_id:args[1],study:args[1],notebook:args[1]+'/study.ipynb'};
    },
    openStudy:name=>name === 'a' ? new Promise(resolve=>{finishFirst=resolve;}) : '',
  });
  vm.runInContext(main.slice(main.indexOf('async function dispatchAgent('),main.indexOf('function register(')),context);
  const a = vm.runInContext("dispatchAgent({action:'open_study',study:'a'})", context);
  await new Promise(resolve=>setImmediate(resolve));
  const b = vm.runInContext("dispatchAgent({action:'open_study',study:'b'})", context);
  await new Promise(resolve=>setImmediate(resolve));
  now = 90000;
  timer();
  await new Promise(resolve=>setImmediate(resolve));
  finishFirst('');
  assert.equal((await a).study,'studies/a');
  timer();
  assert.equal((await b).study,'studies/b');
});

test('agent study selectors distinguish a title from another study ID', async () => {
  const unicodeTitle = '🧪'.repeat(159) + 'C';
  const studies = [{name:'a', title:'First', study_id:'uuid-a'}, {name:'b', title:'a', study_id:'uuid-b'}, {name:'c', title:unicodeTitle, study_id:'uuid-c'}];
  const context = vm.createContext({
    state:{agentConnectionEnabled:true,root:'/selected'}, rootRequired:()=>'/selected',
    win:{isDestroyed:()=>false}, active:{}, homeStartup:Promise.resolve(), busy:false,navigation:0,
    withTimeout:require('./lifecycle.cjs').withTimeout, crypto:require('node:crypto'),
    agentStudies:new Map(), sessions:new Map([['/selected',{}]]), unicodeTitle,
    metadataBackend:async (action,_root,args) => action === 'agent-studies' ? {studies} :
      {study_id:args[3], study:args[1], notebook:args[1]+'/study.ipynb'},
    openStudy:async (_name, options) => {
      assert.match(options.expectedStudy.study_id, /^uuid-/);
      return '';
    },
  });
  vm.runInContext(main.slice(main.indexOf('async function dispatchAgent('),main.indexOf('function register(')),context);
  await assert.rejects(vm.runInContext("dispatchAgent({action:'open_study',study:'a'})", context), /Several studies match/);
  assert.equal((await vm.runInContext("dispatchAgent({action:'open_study',study:'a',selector:'id'})", context)).study,'studies/a');
  assert.equal((await vm.runInContext("dispatchAgent({action:'open_study',study:'uuid-b',selector:'id'})", context)).study,'studies/b');
  assert.equal((await vm.runInContext("dispatchAgent({action:'open_study',study:'a',selector:'title'})", context)).study,'studies/b');
  assert.equal((await vm.runInContext("dispatchAgent({action:'open_study',study:unicodeTitle})", context)).study,'studies/c');
});

test('notebook actions honor current workspace grants and recheck identity before dispatch', async () => {
  const notebook = 'studies/one/one.ipynb';
  const binding = {root:'/selected', folder:'studies/one', studyId:'id', notebook};
  const {notebookActions, notebookRequest, operations} = require('../editor-adapters/jupyterlab/notebook-actions.cjs');
  const grants = new Map();
  let calls = 0;
  let metadata = async () => ({notebook});
  const context = vm.createContext({
    state:{agentConnectionEnabled:true,root:'/selected'}, win:{isDestroyed:()=>false}, busy:false,
    agentStudies:new Map([['h', binding]]), agentGrants:grants, operations, notebookActions, notebookRequest,
    metadataBackend:(...args)=>metadata(...args),
    sessions:new Map([['/selected',{view:{webContents:{isDestroyed:()=>false,executeJavaScript:async script=>{
      calls++; assert.match(script,/update_cell/); return {status:'ok'};
    }}}}]]),
    sessionConfigs:new Map([['/selected',{url:new URL('http://127.0.0.1:8888')}]]),
    readNotebook:require('../editor-adapters/jupyterlab/live-notebook.cjs').readNotebook, withTimeout:operation=>operation,
  });
  vm.runInContext(main.slice(main.indexOf('async function dispatchAgent('),main.indexOf('function register(')),context);
  const write = () => vm.runInContext("dispatchAgent({action:'update_cell',handle:'h',cell_id:'cell',source:'hello',expected_revision:'revision'})", context);
  await assert.rejects(write(), /requires permission/);
  grants.set('/selected',{edit:true});
  assert.equal((await write()).status,'ok');
  context.state.root = '/other';
  await assert.rejects(write(), /Select this workspace/);
  context.state.root = '/selected';
  metadata = async () => {grants.clear(); return {notebook};};
  await assert.rejects(write(), /requires permission/);
  metadata = async () => ({notebook:'replacement.ipynb'});
  grants.set('/selected',{edit:true});
  await assert.rejects(write(), /notebook changed/);
  assert.equal(calls,1);
});

test('study note proposals reject stale notes and copy only after local acceptance', async () => {
  const notebook = 'studies/a/a.ipynb';
  const binding = {root:'/fixture', folder:'studies/a', studyId:'uuid-a', notebook};
  let revision = 'r1', response = 1, promptCount = 0;
  let copied;
  const context = vm.createContext({
    win:{isDestroyed:()=>false}, state:{root:'/fixture',agentConnectionEnabled:true}, busy:false,
    agentStudies:new Map([['h', binding]]), operations:{},
    metadataBackend:async(action, root, args)=>{
      assert.equal(action, 'agent-notes');
      assert.equal(root, '/fixture');
      assert.deepEqual([...args].slice(0,4), ['--study','studies/a','--study-id','uuid-a']);
      return {notebook, notes:'studies/a/a-study.md', notes_revision:revision};
    },
    dialog:{showMessageBox:async()=>{promptCount++;return {response};}},
    withTimeout:async result=>result, clipboard:{writeText:text=>{copied=text;}},
  });
  vm.runInContext(main.slice(main.indexOf('async function dispatchAgent('),main.indexOf('function register(')),context);
  const suggest = () => vm.runInContext(`dispatchAgent({action:'propose_study_note', handle:'h',
    expected_notes_revision:'r1', text:'Check the residual structure.', reference_kind:'step', reference:'PCA'})`, context);
  assert.equal((await suggest()).status, 'dismissed');
  assert.equal(copied, undefined);
  revision = 'r2';
  assert.equal((await suggest()).status, 'revision_conflict');
  assert.equal(promptCount, 1);
  response = 0;
  revision = 'r1';
  assert.equal((await suggest()).status, 'copied_for_review');
  assert.match(copied, /Agent suggestion[\s\S]*Reference \(step\): PCA/);
});

test('workspace change suggestions only open allowed settings on confirmation', async () => {
  let response = 1, rendererReady = true;
  const opened = [];
  const state = {root:'/alias', agentConnectionEnabled:true};
  const context = vm.createContext({
    win:{isDestroyed:()=>false, webContents:{executeJavaScript:async script=>{
      assert.match(script, /openWorkspaceSettings\("software", "\/fixture", \d+\)/);
      return rendererReady;
    }}}, state, busy:false, rootRequired:()=>state.root,
    fs:{realpathSync:root=>{assert.equal(root,'/alias');return '/fixture';}},
    showHome:refresh=>opened.push(refresh),
    dialog:{showMessageBox:async()=>({response})}, withTimeout:async result=>result,
  });
  vm.runInContext(main.slice(main.indexOf('async function dispatchAgent('),main.indexOf('function register(')),context);
  const suggest = section => vm.runInContext(
    `dispatchAgent({action:'propose_workspace_change', section:${JSON.stringify(section)}, suggestion:'Review the plugin version.'})`,
    context,
  );
  assert.equal((await suggest('software')).status, 'dismissed');
  assert.deepEqual(opened, []);
  response = 0;
  await assert.rejects(suggest('install'), /supported settings section/);
  assert.equal((await suggest('software')).status, 'settings_opened');
  assert.deepEqual(opened, [false]);
  rendererReady = false;
  assert.equal((await suggest('software')).status, 'settings_unavailable');
  assert.deepEqual(opened, [false]);
});

test('run archives are routed to the bound study without opening a live notebook',async()=>{
  const notebook='studies/a/test.ipynb';
  const binding={root:'/fixture',folder:'studies/a',studyId:'abc',notebook};
  const context=vm.createContext({
    win:{isDestroyed:()=>false}, state:{root:'/fixture',agentConnectionEnabled:true},
    agentStudies:new Map([['h',binding]]),operations:{},
    metadataBackend:async(action,root,args,input)=>{
      assert.equal(action,'agent-runs');
      assert.deepEqual([...args],['--study','studies/a','--study-id','abc']);
      assert.equal(input.action,'list_notebook_runs');
      return {notebook,runs:[]};
    }
  });
  vm.runInContext(main.slice(main.indexOf('async function dispatchAgent('),main.indexOf('function register(')),context);
  const read=()=>vm.runInContext("dispatchAgent({action:'list_notebook_runs',handle:'h'})",context);
  assert.equal((await read()).study_handle,'h');
  binding.notebook='studies/a/changed.ipynb';
  await assert.rejects(read(),/notebook changed/);
});
test('Desktop routes explicit Project reads to the bound study without opening a notebook', async () => {
  const notebook = 'studies/a/test.ipynb';
  const binding = {root:'/fixture', folder:'studies/a', studyId:'abc', notebook};
  const calls = [];
  const context = vm.createContext({
    win:{isDestroyed:()=>false}, state:{root:'/fixture', agentConnectionEnabled:true},
    agentStudies:new Map([['h', binding], ['scoped', {...binding, scoped:true}]]), operations:{},
    metadataBackend:async(action, root, args, input)=>{
      assert.equal(root, '/fixture');
      assert.deepEqual([...args].slice(0, 4), ['--study','studies/a','--study-id','abc']);
      calls.push([action, [...args].slice(4), input?.kind]);
      return {notebook, status:'ok'};
    }
  });
  vm.runInContext(main.slice(main.indexOf('async function dispatchAgent('), main.indexOf('function register(')), context);
  const read = expression => vm.runInContext(`dispatchAgent(${expression})`, context);
  assert.equal((await read("{action:'read_study_project',handle:'h',kind:'decision'}")).study_handle, 'h');
  await read("{action:'get_study_context',handle:'h',include_project:true}");
  await assert.rejects(read("{action:'get_study_context',handle:'scoped',include_project:true}"), /Use open_study/);
  await assert.rejects(read("{action:'read_study_project',handle:'scoped',kind:'trial'}"), /only permits/);
  assert.deepEqual(calls, [['agent-project', [], 'decision'], ['agent-context', ['--include-project'], undefined]]);
});

test('scientific MCP binds an exact ID without navigation and rejects writes and workspace changes', async () => {
  const state = {root:'/selected', agentConnectionEnabled:true};
  const study = {name:'original', study_id:' synthetic-id ', title:'PCA', notebook:'studies/original/study.ipynb'};
  let notebookOpen = true, savedCheck, onLiveRead, notesVersion = 0;
  const contents = {isDestroyed:()=>false, executeJavaScript:async()=>{
    onLiveRead?.();
    return notebookOpen ? {
      status:'open', revision:'latest', cells:[{index:0, type:'code', source:{text:'x = 1'}, outputs:['private']}]
    } : {status:'notebook_closed'};
  }};
  const legacy = {root:'/selected', folder:'studies/original', studyId:study.study_id, notebook:study.notebook};
  const context = vm.createContext({state, win:{isDestroyed:()=>false}, rootRequired:()=>state.root,
    crypto:require('node:crypto'), agentWorkspaceEpoch:0, agentStudies:new Map([['legacy', legacy]]),
    path:require('node:path'), fs:{lstatSync:file=>({mtimeNs:file.endsWith('notes.md') ? notesVersion : 0})},
    operations:{execute_cell:'execute'},
    sessions:new Map([['/selected',{view:{webContents:contents}}]]),
    sessionConfigs:new Map([['/selected',{url:{origin:'http://127.0.0.1'}}]]),
    withTimeout:promise=>promise, readNotebook:()=>{},
    metadataBackend:async (action, _root, args) => {
      if (action === 'agent-studies') return {studies:[study]};
      if (action === 'agent-context') await savedCheck?.();
      return {study:'studies/original', study_id:study.study_id, notebook:study.notebook,
        notes:'studies/original/notes.md',
        ...(action === 'agent-context' && args.includes('--include-notes-revision') ? {notes_revision:'sha256-test'} : {})};
    },
    openStudy:()=>assert.fail('The read-only binding must not open a notebook')});
  vm.runInContext(main.slice(main.indexOf('function invalidateScopedAgentStudies('), main.indexOf('function register(')), context);
  const dispatch = vm.runInContext('dispatchAgent', context);
  const invalidate = vm.runInContext('invalidateScopedAgentStudies', context);
  const listing = await dispatch({action:'list_studies'});
  const request = {action:'bind_study', study_id:study.study_id, workspace_id:listing.workspace_id};
  const binding = await dispatch(request);
  assert.equal((await dispatch(request)).study_handle, binding.study_handle);
  assert.equal((await dispatch({action:'get_study_context', handle:binding.study_handle})).study_id, study.study_id);
  assert.equal((await dispatch({action:'get_study_context', handle:binding.study_handle})).notes_revision, undefined);
  assert.equal((await dispatch({action:'get_study_context', handle:binding.study_handle,
    include_notes_revision:true})).notes_revision, 'sha256-test');
  const checkLive = () => dispatch({action:'get_study_context', handle:binding.study_handle,
    include_notes_revision:true, include_live_revision:true});
  const liveContext = await checkLive();
  assert.equal(liveContext.notes_revision, 'sha256-test');
  assert.equal(liveContext.live_revision, 'latest');
  assert.equal(liveContext.live_status, 'open');
  assert.equal(liveContext.cells, undefined);
  let releaseSaved;
  const savedStarted = new Promise(started => {
    savedCheck = () => new Promise(resolve => {releaseSaved = resolve; started();});
  });
  const closing = checkLive();
  await savedStarted;
  notebookOpen = false;
  savedCheck = undefined;
  releaseSaved();
  assert.equal((await closing).live_status, 'notebook_closed');
  notebookOpen = true;
  onLiveRead = () => {notesVersion++;};
  assert.equal((await checkLive()).scope_changed, true);
  onLiveRead = undefined;
  await assert.rejects(dispatch({...request, study_id:'synthetic-id'}), /exact study ID/);
  await assert.rejects(dispatch({action:'execute_cell', handle:binding.study_handle}), /only permits scientific reading/);
  await assert.rejects(dispatch({action:'read_notebook_cell', handle:binding.study_handle, output:0}), /only permits reading cell source/);
  const preview = {action:'read_open_notebook', offset:0};
  const scoped = await dispatch({...preview, handle:binding.study_handle});
  assert.deepEqual(JSON.parse(JSON.stringify(scoped.cells)), [{index:0, type:'code'}]);
  assert.deepEqual((await dispatch({...preview, handle:'legacy'})).cells[0].outputs, ['private']);
  state.root = '/other';
  invalidate();
  await assert.rejects(dispatch(request), /workspace changed/);
  state.root = '/selected';
  invalidate();
  await assert.rejects(dispatch(request), /workspace changed/);
  await assert.rejects(dispatch({action:'get_study_context', handle:binding.study_handle}), /handle is unavailable/);
  assert.equal((await dispatch({action:'get_study_context', handle:'legacy'})).study_id, study.study_id);
  const current = await dispatch({action:'list_studies'});
  const rebound = await dispatch({...request, workspace_id:current.workspace_id});
  assert.notEqual(rebound.study_handle, binding.study_handle);
});

test('Home creates the NMR exercise without requesting the FTIR preview', async () => {
  const elements = new Map();
  const get = id => {
    if (!elements.has(id)) elements.set(id, {
      dataset: {}, append(){}, replaceChildren(){}, addEventListener(){}, showModal(){}, close(){},
    });
    return elements.get(id);
  };
  const document = {documentElement:{dataset:{}}, getElementById:get, querySelectorAll:()=>[], createElement:get};
  let created;
  const window = {assistant:{
    status:async()=>({root:'/workspace',status:'ready',studies:[]}),
    homeReady(){}, inventory:async()=>({versions:[]}), onHome(){},
    createStudy:async(...args)=>{created=args; return {};},
  }};
  vm.runInContext(fs.readFileSync(path.join(__dirname,'home.js'),'utf8'),
    vm.createContext({document,window,matchMedia:()=>({addEventListener(){}})}));
  await new Promise(resolve=>setImmediate(resolve));
  await get('help-nmr').onclick();
  assert.equal(get('demo-spectrum').hidden, true);
  assert.equal(get('demo-software').hidden, false);
  get('copy-demo').onclick();
  get('new-study').onsubmit({preventDefault(){},currentTarget:get('new-study')});
  await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(created.slice(0,3), ['Example 1D NMR study','nmr',undefined]);
});

test('Desktop routes validated proposals through panel approval and rechecks access', async()=>{
  const {workflowReviewer}=await import('../bridge-frontend/workflow-proposal.js');
  const root='/fixture', study='studies/a', notebook=study+'/a.ipynb', studyId='uuid-a';
  const binding={root,folder:study,studyId,notebook};
  const state={root,agentConnectionEnabled:true};
  const entry={loaded:true,revision:1,sequence:1};
  const local={guides:[{id:'pca'}]};
  const after=[{id:'pca'},{id:'pls'}];
  let answer=false, revoke=false, writes=0, edit=false;
  const review=workflowReviewer({
    current:preview=>preview.study_id===studyId ? local : null,
    persistence:{entries:new Map([[study,entry]]),write:async(folder,body)=>{
      writes++;
      assert.equal(folder,study);
      assert.equal(body.revision,1);
      assert.deepEqual(JSON.parse(JSON.stringify(body.guides)),after);
      return {revision:2,guides:after};
    }},
    confirm:async()=>{
      if (revoke) state.agentConnectionEnabled=false;
      if (edit) {entry.dirty=true;local.guides[0].title='My changes';}
      return answer;
    },
    save:apply=>apply()
  });
  const commands={hasCommand:()=>true,execute:(name,args)=>{
    assert.equal(name,'scpy-assistant:review-workflow');
    return review(args);
  }};
  const url={origin:'http://localhost:1234'};
  const webContents={isDestroyed:()=>false,executeJavaScript:script=>
    vm.runInNewContext(script,{window:{jupyterapp:{commands}},location:url})};
  const context=vm.createContext({
    win:{isDestroyed:()=>false},state,busy:false,operations:{},
    agentStudies:new Map([['h',binding],['read',{...binding,scoped:true}]]),
    sessions:new Map([[root,{view:{webContents}}]]),sessionConfigs:new Map([[root,{url}]]),
    withTimeout:async result=>result,metadataBackend:async action=>{
      assert.equal(action,'agent-workflow-preview');
      return {study,notebook,study_id:studyId,status:'preview',context_revision:1,after};
    }
  });
  vm.runInContext(main.slice(main.indexOf('async function dispatchAgent('),main.indexOf('function register(')),context);
  const suggest=(handle='h')=>context.dispatchAgent({action:'propose_study_workflow',handle,guides:after,expected_context_revision:1});
  await assert.rejects(suggest('read'),/only permits/);
  assert.equal((await suggest()).status,'dismissed');
  answer=true;
  edit=true;
  assert.equal((await suggest()).status,'revision_conflict');
  assert.equal(local.guides[0].title,'My changes');
  assert.equal((await suggest()).status,'revision_conflict');
  edit=entry.dirty=false;
  assert.equal(writes,0);
  assert.equal((await suggest()).status,'applied');
  assert.equal(entry.revision,2);
  assert.equal(local.guides,after);
  assert.equal((await suggest()).status,'revision_conflict');
  entry.revision=1;
  revoke=true;
  await assert.rejects(suggest(),/connection changed/);
  assert.equal(writes,1);
});
