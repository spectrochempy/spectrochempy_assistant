import {test} from 'node:test';
import assert from 'node:assert/strict';
import {appendSelectedData} from '../selected-data.js';
function fixture() {
  const cells=[{source:'Unsaved original',outputs:[{text:'Existing results'}]}];
  const shared={cells,transact:fn=>fn(),insertCells:(i,values)=>cells.splice(i,0,...values)};
  const widget={isDisposed:false,context:{path:'studies/a/a.ipynb',model:{dirty:true,sharedModel:shared}},content:{}};
  const option={code:'selected_data_path = "data/fid"'};
  const plan={notebook:widget.context.path,markdown:'## Selected data',options:[option]};
  return {widget,plan,option,cells};
}
test('append uses live dirty notebook and retains old cells/results; new code has no outputs',()=>{
  const f=fixture();const original=f.cells[0];
  appendSelectedData(f.widget,f.plan,f.option,()=>true);
  assert.equal(f.cells[0],original);assert.equal(f.cells.length,3);
  assert.equal(f.cells[2].execution_count,null);assert.deepEqual(f.cells[2].outputs,[]);
  assert.equal(f.widget.content.activeCellIndex,2);
});
test('changed study, wrong document and read-only notebook never receive cells',()=>{
  for(const mode of ['stale','wrong','readonly']) {
    const f=fixture();
    if(mode==='wrong')f.widget.context.path='studies/b/b.ipynb';
    if(mode==='readonly')f.widget.context.model.readOnly=true;
    assert.throws(()=>appendSelectedData(f.widget,f.plan,f.option,()=>mode!=='stale'));
    assert.equal(f.cells.length,1);
  }
});
