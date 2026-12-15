import test from 'node:test';
import assert from 'node:assert/strict';
import {changedSpan,VariantReferences,variantTarget,previousSources} from '../code-variants.js';

function setup() {
  let source='pca = scp.PCA(n_components=0.999)';
  const cell={type:'code',id:'fit',sharedModel:{getSource:()=>source,setSource:text=>{source=text;}}};
  const widget={content:{model:{cells:{length:1,get:()=>cell}}},context:{path:'a.ipynb'}};
  const block={target:'step-1',cell_links:{'step-1':['fit']}};
  const target=variantTarget(widget,{notebook:'a.ipynb',study_id:'a'},block,'step-1','fit',()=>true);
  return {cell,widget,block,target};
}

test('archive before replacement and offer original code for restoration',async()=>{
  const {cell,target}=setup();
  const versions=[];
  await target.apply('new',async entry=>{
    assert.equal(cell.sharedModel.getSource(),entry.before);
    versions.push({...entry,saved:new Date().toISOString()});
  });
  assert.equal(cell.sharedModel.getSource(),'new');
  assert.deepEqual([...previousSources(versions,'new').keys()],[target.before]);
});

test('failed save, changed editor and concurrent input cannot overwrite code',async()=>{
  const {cell,widget,target}=setup();
  await assert.rejects(target.apply('new',async()=>{throw Error('offline');}),/offline/);
  assert.equal(cell.sharedModel.getSource(),target.before);
  widget.content.model.readOnly=true;
  await assert.rejects(target.apply('new',assert.fail),/Cannot edit/);
  widget.content.model.readOnly=false;
  await assert.rejects(target.apply('new',async()=>cell.sharedModel.setSource('newer')),/not applied/);
  assert.equal(cell.sharedModel.getSource(),'newer');
});

test('toolbar allows an unlinked code cell only while that same cell is active',async()=>{
  const {widget,cell}=setup();
  const open=()=>variantTarget(widget,{notebook:'a.ipynb',study_id:'a'},null,null,'fit',()=>true);
  assert.throws(open,/Cannot edit/);
  widget.content.activeCell={model:cell};
  const target=open();
  await assert.rejects(target.apply('new',async()=>{ widget.content.activeCell=null; }),/not applied/);
  assert.equal(cell.sharedModel.getSource(),target.before);
  widget.content.activeCell={model:cell};
  await open().apply('new',async({before,proposal})=>{
    assert.equal(before,target.before);
    assert.equal(proposal,'new');
  });
  assert.equal(cell.sharedModel.getSource(),'new');
});

test('direct edits retain one reference until execution and undo clears the difference',()=>{
  const {cell}=setup();
  const refs=new VariantReferences();
  const original=cell.sharedModel.getSource();
  refs.observe(cell);
  cell.sharedModel.setSource('edited');
  refs.observe(cell);
  assert.equal(refs.previous(cell),original);
  cell.sharedModel.setSource(original);
  assert.equal(refs.previous(cell),null);
  cell.sharedModel.setSource('executed');
  cell.executionCount=2;
  cell.isDirty=false;
  refs.observe(cell);
  assert.equal(refs.previous(cell),null);
  cell.sharedModel.setSource('newer');
  cell.isDirty=true;
  refs.observe(cell);
  assert.equal(refs.previous(cell),'executed');
  assert.equal(refs.previous({...cell}),null);
});

test('variant comparison preserves the complete source including insertions and deletions',()=>{
  assert.deepEqual(changedSpan('n=2\n','n=13\n'),[['n=','2','\n'],['n=','13','\n']]);
  assert.deepEqual(changedSpan('a','ab'),[['a','',''],['a','b','']]);
  assert.deepEqual(changedSpan('abc','bc'),[['','a','bc'],['','','bc']]);
});
