import {executeCells,preflight,runRange} from '../notebook-run.js';
import {executionEvidence} from '../notebook-workflow.js';
import test from 'node:test';
import assert from 'node:assert/strict';
import {pcaBranch,captureBranch} from '../pca-branch.js';

function example() {
  const sources=['X = scp.read("ir.spg")','p = scp.PCA(n_components=5)\n_ = p.fit(X)\np.result',
    '_ = p.plot_scree()', 'p.plot_score()'];
  const cells=sources.map((source,i)=>({id:'c'+i,type:'code',source}));
  const block={steps:[{enabled:true},{enabled:true}],cell_links:{'step-0':['c1'],'step-1':['c1','c2','c3']}};
  const items=cells.map((c,i)=>({...c,executionCount:i+1,getMetadata:()=>undefined,
    outputs:{length:0},sharedModel:{getSource:()=>c.source,getOutputs:()=>[]}}));
  const models={length:items.length,get:i=>items[i]};
  return {cells,block,models,items,branch:pcaBranch(cells,block,'c1')};
}

test('manual runs advance the suffix including unrelated code but skipping text and blanks',()=>{
  const {models,cells,items}=example();
  for (const [type,source] of [['markdown','note'],['code','  '],['raw','text'],['code','export()']]) {
    cells.push({id:'c'+cells.length,type,source});
    items.push({executionCount:cells.length});
  }
  const remaining=()=>executionEvidence(cells,models).remaining;
  assert.deepEqual(runRange(cells,4),[7]);
  assert.deepEqual(runRange(cells),[0,1,2,3,7]);
  assert.deepEqual(remaining(),[]);
  items[1].isDirty=true;
  assert.deepEqual(remaining(),[1,2,3,7]);
  items[1].isDirty=false;
  items[1].executionCount=9;
  assert.deepEqual(remaining(),[2,3,7]);
  items[2].executionCount=10;
  assert.deepEqual(remaining(),[3,7]);
  items[3].executionCount=11;
  assert.deepEqual(remaining(),[7]);
});

test('reject mixed code, other owners, arguments, disabled steps and ambiguous links',()=>{
  for (const source of ['p.plot_score(); save()', 'p.plot_scree(file="x")','q.plot_score()','p = obj','p.plot_score()\nother()']) {
    const {cells,block}=example();
    cells[2].source=source;
    assert.equal(pcaBranch(cells,block,'c1'),null);
  }
  const {cells,block}=example();
  block.steps[1].enabled=false;
  assert.equal(pcaBranch(cells,block,'c1'),null);
  block.steps[1].enabled=true;
  cells[2].id='c3';
  assert.equal(pcaBranch(cells,block,'c1'),null);
});

test('archive only inert display fields, not rich HTML or live objects',()=>{
  const {branch,cells,models,items}=example();
  items[2].outputs={length:1,get:()=>({data:{'text/html':'sensitive','image/png':'fake','text/plain':'Figure'}})};
  const saved=captureBranch(branch,cells,models);
  assert.deepEqual(saved[1].outputs,[{text:'Figure',png:'fake'}]);
  assert.equal(saved.length,3);
});

test('do not continue after a changed cell, kernel switch or execution error',async()=>{
  for (const change of ['source','kernel','error']) {
    const {cells,items,models}=example();
    const notebook={model:{cells:models},widgets:[],deselectAll(){},get activeCell(){return {model:items[this.activeCellIndex]};}};
    const widget={content:notebook,context:{},sessionContext:{session:{kernel:{status:'idle'}}}};
    const ran=[];
    const commands={execute:async()=>{
      ran.push(notebook.activeCellIndex);
      if (change==='kernel') widget.sessionContext.session.kernel={status:'idle'};
      if (change==='source') items[3].sharedModel.getSource=()=>'different';
      return change!=='error';
    }};
    await assert.rejects(executeCells(widget,cells,[2,3],commands,()=>true));
    assert.deepEqual(ran,[2]);
  }
});

test('updated fit parameters follow the linked fit only and preserve researcher labels',async()=>{
  const {currentFits}=await import('../pca-branch.js');
  const {block}=example();
  const fit={text:'Fit 1 · PCA on X · n_components=5',ids:['c1']};
  const scan={paths:[{steps:[fit]}]};
  block.steps[0].text='Fit 1 · PCA on X · n_components=0.999';
  assert.equal(currentFits(scan,block).get('step-0'),fit);
  block.steps[0].text='Inspect first five components';
  assert.equal(currentFits(scan,block).size,0);
});

test('preflight checks the entire suffix before the first command',()=>{
  const {items,models}=example();
  const widget={content:{model:{cells:models}},context:{}};
  for (const metadata of [{editable:false},{jupyter:{source_hidden:true}},{execution:{paused:true}}]) {
    items[3].getMetadata=key=>metadata[key];
    assert.throws(()=>preflight(widget,[1,2,3]),/hidden cells/);
    assert.doesNotThrow(()=>preflight(widget,[1,2]));
  }
  widget.context.contentsModel={writable:false};
  assert.throws(()=>preflight(widget,[1]),/editable notebook/);
});

test('missing, failed and repeated counts all mark every later code cell for rerun',()=>{
  const {cells,models,items}=example();
  for (const state of [{executionCount:null},{executionCount:1},
    {executionCount:2,outputs:{length:1,get:()=>({type:'error'})}}]) {
    Object.assign(items[1],state);
    assert.deepEqual(executionEvidence(cells,models).remaining,[1,2,3]);
  }
});

test('later branches retain their own outputs during an earlier archive request',async()=>{
  const {captureCompletedBranches}=await import('../pca-branch.js');
  const {cells,models,items}=example();
  const branches=[{branch:{index:0,plots:[1]}},{branch:{index:2,plots:[3]}}];
  items[3].outputs={length:1,get:()=>({data:{'text/plain':'original'}})};
  const snapshots=captureCompletedBranches(branches,cells,models,executionEvidence(cells,models).evidence);
  await Promise.resolve();
  items.splice(1,1);
  assert.equal(snapshots[1][1][1].id,'c3');
  assert.equal(snapshots[1][1][1].outputs[0].text,'original');
});

test('an extra bookmark keeps PCA history without enabling automatic relabelling',async()=>{
  const {pcaHistoryFits,currentFits}=await import('../pca-branch.js');
  const {block,cells,models}=example();
  block.steps[0].text='Fit 1 · PCA on X · n_components=3';
  block.cell_links['step-0'].push('c3');
  const scan=executionEvidence(cells,models);
  assert.equal(currentFits(scan,block).size,0);
  assert.deepEqual(pcaHistoryFits(scan,block).get('step-0').ids,['c1']);
});
