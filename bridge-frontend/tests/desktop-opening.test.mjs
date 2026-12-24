import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {observeRestore,openingApproval,pythonSessionState,freshSessionGuard} from '../restore-session.js';
import {prepareRun,preflight,runRange,executeCells,modelSummary} from '../notebook-run.js';
import {snapshot} from '../workflow-preview.js';
import {cellLabels} from '../workflow-cells.js';
import {captureCells} from '../run-comparison.js';
import {notebookWorkflows,executionEvidence} from '../notebook-workflow.js';
import {captureCompletedBranches} from '../pca-branch.js';

const source=readFileSync(new URL('../assistant-panel.js',import.meta.url),'utf8');
const runNotebook=source.slice(source.indexOf('    const runNotebook=async'),
  source.indexOf('    const references=new VariantReferences',source.indexOf('    const runNotebook=async')));
const desktopOpened=source.slice(source.indexOf('    if (desktop) window.scpyDesktopStudyOpened='),
  source.indexOf("    app.commands.addCommand('scpy-assistant:ready'",source.indexOf('    if (desktop) window.scpyDesktopStudyOpened=')));
assert.ok(runNotebook.includes('openingApproval') && desktopOpened.includes('freshSessionGuard'),
  'expected the panel implementation to be present');

const tick=()=>new Promise(resolve=>setImmediate(resolve));
const signal=()=>{
  const handlers=new Set();
  return {connect:fn=>handlers.add(fn),disconnect:fn=>handlers.delete(fn),
    emit:value=>{for(const fn of handlers) fn(null,value);}};
};
const element=()=>({append(){},prepend(){},style:{}});
class Widget{constructor({node}){this.node=node;} dispose(){}}
const approvalKey='scpy:approved:'+JSON.stringify(['study','studies/study/study.ipynb']);

function fixture({approvedSource='x = 1',source='x = 1',onCheckpoint=null}={}) {
  const saved=new Map();
  const previousLocal=globalThis.localStorage, previousSession=globalThis.sessionStorage;
  globalThis.localStorage={getItem:k=>saved.get(k),setItem:(k,v)=>saved.set(k,v),removeItem:k=>saved.delete(k)};
  globalThis.sessionStorage={getItem:()=> '1',setItem(){},removeItem(){}};
  let currentSource=source;
  const cell={id:'a',type:'code',executionCount:null,isDirty:false,outputs:{length:0},getMetadata(){},
    sharedModel:{getSource:()=>currentSource,getOutputs:()=>[]}};
  const notebook={model:{cells:{length:1,get:()=>cell},toJSON:()=>({cells:[]})},
    deselectAll(){},activeCellIndex:0,isSelected:()=>false,widgets:[{model:cell}],
    get activeCell(){return {model:cell};}};
  const kernel={name:'python3',status:'idle',connectionStatus:'connected',
    info:{language_info:{name:'python'}},statusChanged:signal(),connectionStatusChanged:signal(),
    iopubMessage:signal(),requestHistory:async()=>({header:{session:'new'},content:{history:[]}})};
  const context={kernelChanged:signal(),session:{kernel}};
  const widget={sessionContext:context,content:notebook,context:{contentsModel:{writable:true}},
    isDisposed:false};
  const study={study_id:'study',notebook:'studies/study/study.ipynb',folder:'study'};
  let executions=0, dialogs=0, saves=0, checkpoints=0;
  const inputs=[];
  const dialogCalls=[];
  const status={textContent:'',dataset:{}};
  const app={shell:{currentWidget:widget},commands:{execute:async()=>{
    executions++; cell.executionCount=1; return true;
  }}};
  const document={hidden:false,createElement:tag=>({tag,checked:false,style:{},setAttribute(){}})};
  const window={};
  const orderNotice={childElementCount:0};
  const scope={
    desktop:true,window,document,app,status,Widget,element,orderNotice,settings:{baseUrl:'/'},
    openingRequest:0,openingMode:'ask',updateRestore(){},
    selected:()=>study,activeNotebook:()=>notebook,observedNotebook:notebook,restoreRun:{onclick(){}},
    busy:false,editing:null,dialog:null,restoring:false,closingTabs:0,
    snapshot,pythonSessionState,freshSessionGuard,openingApproval,prepareRun,preflight,runRange,
    executeCells,modelSummary,cellLabels,captureCells,notebookWorkflows,executionEvidence,
    captureCompletedBranches,activeGuides:{forStudy:()=>({guides:[]})},
    analyzeNotebook:async()=>({}),displayedRuns:new WeakMap(),runIndexes:new WeakMap(),
    managedRuns:new WeakSet(),branchRequest:async()=>({revision:1}),
    saveRun:async()=>{saves++;},
    Notification:{warning(){}},Dialog:{cancelButton(){return{};},okButton(){return{};}},
    showDialog:async({title})=>{dialogs++; dialogCalls.push(title);
      for(const input of inputs) if(input.tag==='input') input.checked=false;
      return {button:{accept:false}};},
    request:async(url,options)=>{
      if(options?.action==='checkpoint'){checkpoints++; if(onCheckpoint) onCheckpoint();}
      return {path:'history/backup.ipynb'};
    },
    setTimeout,
    run:async action=>{try{await action();}catch(error){status.textContent=error.message;}}
  };
  // Capture the approval checkbox created for review paths.
  const create=document.createElement;
  document.createElement=tag=>{const node=create(tag); inputs.push(node); return node;};
  vm.runInNewContext(runNotebook+desktopOpened,scope);
  const remember=async()=>{
    const approval=await openingApproval('gen',study,kernel,[{type:'code',source:approvedSource}]);
    approval.remember();
  };
  return {
    approvalKey, kernel, context, widget, status, saved, remember,
    setSource:value=>{currentSource=value;},
    source:()=>currentSource, executions:()=>executions, dialogs:()=>dialogs,
    saves:()=>saves, checkpoints:()=>checkpoints, dialogCalls:()=>dialogCalls,
    restoreLater:async()=>{
      let dismissed;
      const stop=observeRestore(context,value=>{dismissed=value;});
      await tick();
      return {dismissed:()=>dismissed,stop};
    },
    open:()=>window.scpyDesktopStudyOpened(widget,'study',{mode:'auto',generation:'gen'}),
    cleanup:()=>{
      if(previousLocal===undefined) delete globalThis.localStorage; else globalThis.localStorage=previousLocal;
      if(previousSession===undefined) delete globalThis.sessionStorage; else globalThis.sessionStorage=previousSession;
    }
  };
}

test('approved automatic opening runs after Later dismissed the restore reminder',async()=>{
  const f=fixture();
  try {
    await f.remember();
    const later=await f.restoreLater();
    assert.equal(later.dismissed(),null);
    await f.open();
    assert.equal(f.executions(),1);
    assert.equal(f.dialogs(),0);
    assert.equal(f.checkpoints(),1);
    assert.equal(f.saves(),1);
    assert.equal(f.source(),'x = 1');
    assert.equal(f.status.textContent,'Ran 1 code cells. Backup: history/backup.ipynb');
    later.stop();
  } finally {f.cleanup();}
});

test('without saved approval automatic opening asks for review and Cancel leaves the notebook untouched',async()=>{
  const f=fixture();
  try {
    await f.open();
    assert.equal(f.executions(),0);
    assert.equal(f.dialogs(),1);
    assert.equal(f.dialogCalls()[0],'Review cells to run');
    assert.equal(f.source(),'x = 1');
    assert.equal(f.saved.has(f.approvalKey),false);
  } finally {f.cleanup();}
});

test('review after an edited cell preserves the edit and clears the stale approval',async()=>{
  const f=fixture();
  try {
    await f.remember();
    assert.equal(f.saved.has(f.approvalKey),true);
    f.setSource('x = 2');
    await f.open();
    assert.equal(f.executions(),0);
    assert.equal(f.dialogs(),1);
    assert.equal(f.dialogCalls()[0],'Review cells to run');
    assert.equal(f.source(),'x = 2');
    assert.equal(f.saved.has(f.approvalKey),false);
  } finally {f.cleanup();}
});

test('automatic opening stops when the session receives input or restarts during the checkpoint',async()=>{
  for (const event of ['input','restart']) {
    const f=fixture({onCheckpoint:()=>{
      if (event==='input') f.kernel.iopubMessage.emit({header:{msg_type:'execute_input'}});
      else {f.kernel.statusChanged.emit('restarting'); f.kernel.statusChanged.emit('idle');}
    }});
    try {
      await f.remember();
      await f.open();
      assert.equal(f.executions(),0,event);
      assert.equal(f.dialogs(),0,event);
      assert.equal(f.source(),'x = 1',event);
      assert.match(f.status.textContent,/Notebook changed\. No cells ran\./,event);
    } finally {f.cleanup();}
  }
});
