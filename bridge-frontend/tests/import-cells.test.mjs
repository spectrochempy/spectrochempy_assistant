import test from 'node:test';
import assert from 'node:assert/strict';
import {insertWorkflowCell} from '../import-cells.js';

import {readHint,readHints} from '../read-hints.js';

function setup() {
  const cells = [{id:'first',outputs:['kept']},{id:'next'}];
  const model = {
    cells:{get:i=>cells[i],get length(){return cells.length;}},
    sharedModel:{insertCell(index,value){
      const cell = {...value,id:'created',type:value.cell_type,sharedModel:{getSource:()=>value.source}};
      cells.splice(index,0,cell);
      return cell;
    }}
  };
  const study = {notebook:'study.ipynb',study_id:'mine'};
  const widget = {context:{model,path:study.notebook},content:{model,activeCellIndex:0}};
  const block = {target:'step-0'};
  const plan = {...study,code:"spectra = scp.load('data/sample.scp')\nspectra"};
  return {cells,widget,block,plan,insert:()=>insertWorkflowCell(widget,study,block,'step-0','first',plan)};
}

test('insert an unexecuted linked cell below the original and recover the dataset name',()=>{
  const {cells,widget,block,insert} = setup();
  assert.equal(insert(),1);
  assert.deepEqual(cells.map(c=>c.id),['first','created','next']);
  assert.deepEqual(cells[0].outputs,['kept']);
  assert.equal(cells[1].execution_count,null);
  assert.deepEqual(cells[1].outputs,[]);
  assert.equal(widget.content.activeCellIndex,1);
  assert.deepEqual(block.cell_links,{'step-0':['created']});
  assert.equal(readHint(readHints(widget.content),block).variable,'spectra');
  cells[1].sharedModel.getSource=()=>'ir = scp.read_omnic("raw.spa")';
  assert.equal(readHint(readHints(widget.content),block).variable,'ir');
});

test('reject stale previews, read-only notebooks and full steps before insertion',()=>{
  for (const change of [
    f=>f.widget.content.activeCellIndex=1,
    f=>f.widget.context.model.readOnly=true,
    f=>f.widget.context.path='other.ipynb',
    f=>f.plan.study_id='other',
    f=>f.block.target='step-1',
    f=>f.block.cell_links={'step-0':Array(32).fill('full')}
  ]) {
    const f=setup();
    change(f);
    assert.throws(f.insert,/changed|read-only/);
    assert.equal(f.cells.length,2);
  }
});

function notebook(...sources) {
  const cells=sources.map((source,i)=>({id:String(i),type:source===null?'markdown':'code',
    sharedModel:{getSource:()=>source}}));
  return {model:{cells:{length:cells.length,get:i=>cells[i]}}};
}

test('gallery paths cross Markdown and remain notebook-local, even after edits',()=>{
  const read='ndd = scp.nmr.read(path, expno=1, remove_digital_filter=True)';
  const model=notebook('import spectrochempy as scp\npath = "nmrdata/bruker"',null,read);
  assert.deepEqual(readHint(readHints(model),{}),
    {variable:'ndd',reader:'scp.nmr.read',id:'2',index:2,path:'nmrdata/bruker'});
  model.model.cells.get(0).sharedModel.getSource=()=>'path = "other"';
  assert.equal(readHints(model)[0].path,'other');
  assert.equal(readHints(notebook(read))[0].path,undefined);
  assert.equal(readHints(notebook('path="old"','path=get_path()',read))[0].path,undefined);
  assert.equal(readHints(notebook('X = scp.read(get_path())'))[0].path,undefined);
});

test('multiple reads need a link, strings and notebook magics are ignored',()=>{
  const hints=readHints(notebook('X = scp.read_omnic("a.spa")',"Y = scp.load('b.scp')",
    '%%bash\nZ = scp.read("wrong")','"""\nW = scp.read("wrong")\n"""'));
  assert.equal(hints.length,2);
  assert.equal(readHint(hints,{}),undefined);
  assert.equal(readHint(hints,{cell_links:{'step-0':['1']}}).path,'b.scp');
});
