const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, 'main.cjs'), 'utf8');

function studyHandlers() {
  const handlers = new Map(), calls = [], opened = [];
  const state = {root:'/workspace'};
  const context = vm.createContext({state, navigation:0, galleryDraft:undefined,
    register:(name, handler)=>handlers.set(name, handler), rootRequired:()=>state.root,
    backend:async(action, root, args)=>{calls.push({action, root, args:[...args]});context.navigation++;return {study:'new-study'};},
    openStudy:async(name,_configureAI,{requestedNavigation})=>{assert.equal(requestedNavigation,0);opened.push(name);return 'Study opened';}, settingsAction(){}, win:{},
    dialog:{showOpenDialog:async()=>({canceled:false,filePaths:['/original measurements/échantillon']})}
  });
  vm.runInContext(source.slice(source.indexOf('  let studyDataSelection;'), source.indexOf("  register('scpy:pick-plugin'")), context);
  return {handlers, calls, opened, state};
}

test('study options preserve the native-picked data path, language and deferred opening', async()=>{
  const {handlers,calls,opened}=studyHandlers();
  const data = await handlers.get('scpy:pick-folder')('study-data');
  const result = await handlers.get('scpy:create-study')('Étude', false, undefined,
    {language:'fr',data_dir:data,link_data:false,open_after:false});
  assert.deepEqual(calls,[{action:'create',root:'/workspace',args:['--title','Étude','--language','fr','--data-dir',data,'--no-data-link']}]);
  assert.deepEqual(opened,[]);
  assert.equal(result.study,'new-study');
  assert.match(result.message,/Recent studies/);
});

test('the existing title-only study action still opens its notebook',async()=>{
  const {handlers,calls,opened}=studyHandlers();
  await handlers.get('scpy:create-study')('Study');
  assert.deepEqual(calls[0].args,['--title','Study']);
  assert.deepEqual(opened,['new-study']);
});

test('renderer-supplied or cross-workspace data paths cannot bypass native selection',async()=>{
  const {handlers,calls,state}=studyHandlers();
  await assert.rejects(handlers.get('scpy:create-study')('Study',false,undefined,{data_dir:'/unselected'}),/Browse/);
  const data=await handlers.get('scpy:pick-folder')('study-data');
  state.root='/other-workspace';
  await assert.rejects(handlers.get('scpy:create-study')('Study',false,undefined,{data_dir:data}),/Browse/);
  assert.deepEqual(calls,[]);
});

test('invalid study options are rejected before creating files',async()=>{
  const {handlers,calls}=studyHandlers();
  for(const options of [null,[],{language:'unsupported'},{open_after:'false'},{link_data:0},{unknown:true}]) {
    await assert.rejects(handlers.get('scpy:create-study')('Study',false,undefined,options),/study options/);
  }
  assert.deepEqual(calls,[]);
});
