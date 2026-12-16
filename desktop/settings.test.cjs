const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {EventEmitter}=require('node:events');
const source=fs.readFileSync(path.join(__dirname,'main.cjs'),'utf8');

test('management subprocess transports JSON and settles after stdout closes',async()=>{
 const child=new EventEmitter();child.stdout=new EventEmitter();child.stdin=new EventEmitter();
 let input;child.stdin.end=value=>{input=JSON.parse(value);};
 const progress=[];let settled=false;
 const context=vm.createContext({fs:{openSync:()=>1,closeSync(){}},path,app:{getPath:()=>'/private-profile'},controller:{executable:'/controller',prefix:[]},process:{env:{}},
   spawn:(python,args)=>{assert.equal(python,'/controller');assert.equal(args.at(-1),'/fixture with spaces');return child;},
   win:{isDestroyed:()=>false,webContents:{send:(event,text)=>progress.push([event,text])}}});
 vm.runInContext(source.slice(source.indexOf('function settingsBackend('),source.indexOf('async function settingsAction(')),context);
 const result=vm.runInContext('settingsBackend("/fixture with spaces", "preferences-save", {revision:"opaque",values:{datadir:"/data"}})',context).then(value=>{settled=true;return value;});
 assert.equal(input.action,'preferences-save');assert.equal(input.values.revision,'opaque');
 child.stdout.emit('data','{"event":"progress","text":"Valid');child.stdout.emit('data','ating"}\n');
 child.emit('exit',0);await new Promise(resolve=>setImmediate(resolve));assert.equal(settled,false);
 child.stdout.emit('data','{"ok":true,"result":{"saved":true}}\n');child.emit('close',0);
 assert.equal((await result).saved,true);assert.deepEqual(progress,[['scpy:progress','Validating']]);
});

function settingsContext(overrides={}) {
 const context=vm.createContext({path,backend:async()=>({running:true}),rootRequired:()=>'/selected',startupRoots:new Set(),
   dialog:{showMessageBox:async()=>({response:2})},win:{},state:{},saveState(){},updates:{invalidate(){}},
   settingsBackend:()=>assert.fail('cancelled changes must not reach Python'),...overrides});
 vm.runInContext(source.slice(source.indexOf('async function settingsAction('),source.indexOf('function showSettings(')),context);
 return context;
}

test('cancelling software changes never launches a workspace mutation',async()=>{
 const context=settingsContext();
 assert.equal((await vm.runInContext('settingsAction("scientific", {selections:{spectrochempy:{channel:"latest"}}})',context)).cancelled,true);
 await assert.rejects(vm.runInContext('settingsAction("connection", {})',context),/Choose a workspace action/);
});

test('installation uses only the native-picked destination and adopts canonical result',async()=>{
 let saved=0, revoked=0;
 const context=settingsContext({installationDestination:'/native-picked',
   settingsBackend:async(root,action,values)=>{assert.equal(root,'/native-picked');assert.equal(action,'install');return {root:'/canonical-picked'};},
   saveState:()=>{saved++;}, invalidateScopedAgentStudies:()=>{revoked++;}});
 await vm.runInContext('settingsAction("install", {root:"/unselected",channel:"stable"})',context);
 assert.equal(context.state.root,'/canonical-picked');assert.equal(context.installationDestination,undefined);assert.equal(saved,1);
 assert.equal(revoked,1);
});

test('uninstall cancellation after guarded-stop choice preserves software',async()=>{
 const context=settingsContext({dialog:{showMessageBox:async()=>({response:1})},stopRoots:async roots=>{assert.equal(roots[0],'/selected');return false;}});
 assert.equal((await vm.runInContext('settingsAction("uninstall", {})',context)).cancelled,true);
});

test('stopped workspace software confirmation never asks for a save policy',async()=>{
 let applied=false;
 const context=settingsContext({backend:async()=>({running:false}),dialog:{showMessageBox:async(_win,options)=>{assert.deepEqual([...options.buttons],['Apply changes','Cancel']);return {response:0};}},
   settingsBackend:async(root,action,values,saveMode)=>{assert.equal(root,'/selected');assert.equal(saveMode,undefined);applied=true;return {message:'complete'};}});
 assert.equal((await vm.runInContext('settingsAction("scientific", {selections:{spectrochempy:{channel:"stable"}}})',context)).message,'complete');
 assert.equal(applied,true);
});

test('running workspace forwards the explicit manual save choice',async()=>{
 const context=settingsContext({dialog:{showMessageBox:async(_win,options)=>{assert.deepEqual([...options.buttons],['Save and continue','I have saved - continue','Cancel']);return {response:1};}},
   settingsBackend:async(root,action,values,saveMode)=>{assert.equal(saveMode,'manual');return {message:'complete'};}});
 assert.equal((await vm.runInContext('settingsAction("scientific", {selections:{spectrochempy:{channel:"stable"}}})',context)).message,'complete');
});

test('external settings navigation preserves loaded fields and acknowledges entry', async () => {
  const renderer = fs.readFileSync(path.join(__dirname, 'settings.js'), 'utf8');
  let loads = 0, preferences = 0, shown = 0, blocked = false;
  const context = vm.createContext({
    window:{}, overview:{root:'/selected'}, currentPanel:'software', selectedWorkspace:true,
    document:{querySelectorAll:()=>[]},
    perform:async (_label, operation) => {if (!blocked) await operation();},
    loadOverview:async()=>{loads++;}, loadPreferences:async()=>{preferences++;},
    refreshAgentConnection:async()=>{}, screen:()=>{shown++;},
  });
  vm.runInContext(renderer.slice(renderer.indexOf('  function showPanel('),renderer.indexOf('  const actionButton')),context);
  vm.runInContext(renderer.slice(renderer.indexOf('  window.openWorkspaceSettings ='),renderer.indexOf('  async function loadTemplate')),context);
  context.preferenceRoot = '/previous';
  assert.equal(await context.window.openWorkspaceSettings('preferences','/selected'),true);
  assert.equal(loads,0);
  assert.equal(preferences,1);
  assert.equal(shown,1);
  blocked = true;
  assert.equal(await context.window.openWorkspaceSettings('preferences','/selected'),false);
  assert.equal(shown,1);
});

test('notebook opening is local to the workspace and switching off revokes approvals',async()=>{
 let root='/one',generation=0;
 const ctx=settingsContext({rootRequired:()=>root,crypto:{randomUUID:()=>String(++generation)},
   settingsBackend:async(_,action,data)=>{assert.ok(!('notebookOpen' in data));return {};}});
 const mode=async value=>(await ctx.settingsAction(value?'preferences-save':'preferences',value?{notebookOpen:value}:{})).notebookOpen;
 assert.equal(await mode(),'ask');
 await assert.rejects(mode('invalid'),/how to open/);
 assert.equal(await mode('auto'),'auto');
 assert.equal(await mode('auto'),'auto');
 assert.equal(generation,1);
 root='/two';assert.equal(await mode(),'ask');
 root='/one';assert.equal(await mode(),'auto');
 assert.equal(await mode('manual'),'manual');
 await mode('auto');assert.equal(generation,3);
});
