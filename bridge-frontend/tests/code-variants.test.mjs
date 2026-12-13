import test from 'node:test';
import assert from 'node:assert/strict';
import {variantTarget,previousSources} from '../code-variants.js';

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
