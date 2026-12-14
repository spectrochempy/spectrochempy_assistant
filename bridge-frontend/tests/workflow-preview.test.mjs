import test from 'node:test';
import assert from 'node:assert/strict';
import {planWorkflow,insertWorkflow} from '../workflow-preview.js';

function setup(...sources) {
  const cells=sources.map((source,i)=>({id:String(i),type:'code',source}));
  let calls=0,id=0;
  const sharedModel={
    transact(fn){calls++;fn();},
    insertCells(index,items){
      const created=items.map(x=>({...x,type:x.cell_type,id:'new'+id++}));
      cells.splice(index,0,...created);
      return created;
    }
  };
  const model={sharedModel,cells:{get length(){return cells.length;},get(i){
    return {...cells[i],sharedModel:{getSource:()=>cells[i].source}};
  }}};
  const study={notebook:'study.ipynb'};
  const notebook={model};
  const widget={content:notebook,context:{path:study.notebook,model}};
  const block={id:'general-import'};
  const method={block,original:true,choices:[0,1,2,3].map(n=>['step-'+n,{label:'Step '+n}])};
  const generate=async({recipe,variable:v})=>[
    'import spectrochempy as scp\n\n'+v+' = scp.read("file.spa")\n'+v,
    v,'_ = '+v+'.plot()','scp.write('+v+'.copy(), "results/file.scp", overwrite=False)'
  ][Number(recipe.slice(5))];
  return {cells,widget,block,method,plan:(path='file.spa')=>planWorkflow(notebook,[method],{path},generate),
    insert:plan=>insertWorkflow(widget,study,plan),transactions:()=>calls};
}

test('preview is local and insertion uses the edited selection in one transaction',async()=>{
  const f=setup('import spectrochempy as scp');
  const plan=await f.plan();
  assert.equal(f.transactions(),0);
  assert.equal(plan.rows[0].code,'X = scp.read("file.spa")');
  plan.rows[1].includeText=true;
  plan.rows[1].markdown='### Inspect';
  plan.rows[2].code='_ = X.plot(color="red")';
  plan.rows[3].selected=false;
  assert.equal(f.insert(plan),4);
  assert.equal(f.transactions(),1);
  assert.deepEqual(f.cells.map(c=>c.source),['import spectrochempy as scp','X = scp.read("file.spa")',
    '### Inspect','X','_ = X.plot(color="red")']);
  assert.equal(f.cells[2].type,'markdown');
  assert.equal(f.cells[3].execution_count,null);
  assert.deepEqual(f.block.cell_links['step-1'],[f.cells[3].id]);
  assert.equal(f.block.cell_links['step-3'],undefined);
  assert.throws(()=>f.insert(plan),/changed/);
});

test('place inspection between an existing gallery read and plot without duplicating them',async()=>{
  const f=setup('path = "data/bruker"','ndd = scp.nmr.read(path, expno=1)','_ = ndd.plot()');
  const plan=await f.plan();
  assert.deepEqual(plan.rows.filter(r=>r.selected).map(r=>r.position),[2,3]);
  assert.equal(f.insert(plan),2);
  assert.equal(f.cells[2].source,'ndd');
  assert.equal(f.cells[3].id,'2');
  assert.match(f.cells[4].source,/ndd.copy/);
  f.block.cell_links={};
  assert.equal((await f.plan()).rows.filter(row=>row.selected).length,0);
});

test('no automatic insertion with missing data, ambiguous reads, or a stale or read-only notebook',async()=>{
  const f=setup('import spectrochempy as scp');
  const incomplete=await f.plan('');
  assert.match(incomplete.rows[0].reason,/Choose a file/);
  assert.equal(f.insert(incomplete),0);
  const two=setup('A = scp.load("a.scp")','B = scp.load("b.scp")');
  assert.equal(two.insert(await two.plan()),0);
  const plan=await f.plan();
  f.widget.context.model.readOnly=true;
  assert.throws(()=>f.insert(plan),/read-only/);
  f.widget.context.model.readOnly=false;
  f.cells[0].source='edited';
  assert.throws(()=>f.insert(plan),/changed/);
  assert.equal(f.transactions(),0);
});

test('adaptations are Markdown only, marks and broken links are preserved',async()=>{
  const f=setup('X = scp.read("file.spa")');
  f.method.original=false;
  f.block.progress={'step-0':'done','step-1':'skipped'};
  f.block.cell_links={'step-2':['missing']};
  const plan=await f.plan();
  assert.ok(plan.rows.slice(0,3).every(row=>row.reason));
  assert.equal(f.insert(plan),0);
  plan.rows[3].selected=true;
  assert.equal(f.insert(plan),1);
  assert.equal(f.cells.at(-1).type,'markdown');
});

test('only guides with a full set of cell templates are offered for new methods', async () => {
  const {hasCellTemplates,importLabels} = await import('../import-cells.js');
  const {readFileSync} = await import('node:fs');
  const catalogue = JSON.parse(readFileSync(new URL('../../src/scpy_installer/assets/workflow_guides/catalog.json',import.meta.url)));
  const methods = catalogue.guides.filter(hasCellTemplates);
  assert.deepEqual(methods.map(m=>m.id),['general-import']);
  assert.equal(methods[0].steps.length,importLabels.length);
  assert.equal(hasCellTemplates({...methods[0],steps:['one step']}),false);
});
