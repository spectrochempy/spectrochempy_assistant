import test from 'node:test';
import assert from 'node:assert/strict';
import {pairedCells,runLabel,suggestedRun} from '../run-comparison.js';

const fit={source:'pca = scp.PCA(n_components=0.999)'};
const score={source:'pca.plot_score()'};
const scree={source:'_ = pca.plot_scree()'};

test('pair by plot kind and occurrence without implying a missing output exists',()=>{
  const left={cells:[fit,score,scree,score]};
  const right={cells:[fit,scree,score]};
  assert.deepEqual(pairedCells(left,right),[[fit,fit],[score,score],[scree,scree],[score,null]]);
  assert.deepEqual(pairedCells(right),[[fit,null],[scree,null],[score,null]]);
});

test('labels retain the requested variance threshold, not an inferred component count',()=>{
  assert.match(runLabel({cells:[fit],saved:'2026-03-04T00:00:00Z'},2),/^#3 · n_components=0\.999 · /);
});

test('workflow ranges pair by cell identity, even when a partial run starts later',()=>{
  const read={id:'a',source:'data = read()'};
  const previous={id:'b',source:'baseline(order=2)'};
  const next={id:'b',source:'baseline(order=k)'};
  assert.deepEqual(pairedCells({cells:[read,previous]},{cells:[next]},true),[[read,null],[previous,next]]);
});

test('archive printed results and distinguish stderr from stdout',async()=>{
  const {captureCells}=await import('../run-comparison.js');
  const streams=[{name:'stdout',text:['4','2\n']},{name:'stderr',text:'warning'}];
  const outputs={length:2,get:i=>({type:'stream',toJSON:()=>streams[i]})};
  const [saved]=captureCells([0],[{id:'a',source:'print(42)'}],{get:()=>({executionCount:1,outputs})});
  assert.deepEqual(saved.outputs,[{text:'42\n'},{text:'[stderr] warning'}]);
});

test('suggest only a complete match for the linked code cells',()=>{
  const models=['fit','plot'].map((id,i)=>({id,type:'code',executionCount:i+1,sharedModel:{getSource:()=>id}}));
  const live={length:2,get:i=>models[i]};
  const cells=models.map(m=>({id:m.id,source:m.id,count:m.executionCount}));
  const runs=[{cells},{cells:[cells[0]]}];
  assert.equal(suggestedRun(runs,live,['fit','plot','markdown']),0);
  assert.equal(suggestedRun(runs,live,['fit']),1);
  assert.equal(suggestedRun(runs,live,[]),-1);
  models[0].isDirty=true;
  assert.equal(suggestedRun(runs,live,['fit']),-1);
  models[0].isDirty=false;
  models[0].executionCount=4;
  assert.equal(suggestedRun(runs,live,['fit']),-1);
});

import {layoutRows,sourceNotebook} from '../run-comparison.js';

test('partial runs distinguish changes in source, order and execution coverage',()=>{
  const code=id=>({id,type:'code',source:id});
  const first={layout:['a','b','c','d'].map(code),cells:[code('a')]};
  const next={layout:[{...code('new'),type:'markdown'},code('a'),code('d'),
    {...code('b'),source:'changed'}],cells:[code('d')]};
  const rows=layoutRows(first,next);
  assert.deepEqual(rows.map(r=>r.changes),[['Added'],[],['Order changed'],['Edited','Order changed'],['Removed']]);
  assert.equal(rows[1].cells[1].run,undefined);
  assert.equal(rows[2].cells[1].run.id,'d');
  assert.equal(rows[4].cells[0].id,'c');
  assert.ok(layoutRows({cells:first.cells},next).every(r=>!r.changes.length));
});

test('restore only source in saved order without trusting historical outputs',()=>{
  const version={layout:[{id:'m',type:'markdown',source:'Text'},{id:'a',type:'code',source:'a=1'},
    {id:'r',type:'raw',source:'Raw'}],cells:[{id:'a',outputs:[{text:'previous'}],count:1}]};
  const copy=sourceNotebook(version);
  assert.deepEqual(copy.cells.map(c=>c.cell_type),['markdown','code','raw']);
  assert.deepEqual(copy.cells[1],{id:'a',cell_type:'code',source:'a=1',outputs:[],execution_count:null,metadata:{}});
  assert.throws(()=>sourceNotebook({cells:[]}),/no notebook version/);
});
