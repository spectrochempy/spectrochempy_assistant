import test from 'node:test';
import assert from 'node:assert/strict';
import {needsScpCheck,prepareRun} from '../notebook-run.js';

const cells=[
  {type:'markdown',source:'Study'},
  {type:'code',source:'settings = {}'},
  {type:'code',source:'import spectrochempy as scp  # library'},
  {type:'code',source:'X = scp.read()'},
  {type:'code',source:'X.plot()'}
];
function kernel(present) {
  return {status:'idle',info:Promise.resolve({language_info:{name:'python'}}),
    requestExecute(request) {
      assert.equal(request.code,'');
      assert.equal(request.store_history,false);
      assert.equal(request.silent,true);
      assert.equal(request.allow_stdin,false);
      assert.deepEqual(request.user_expressions,{has_scp:"'scp' in globals()"});
      const has_scp={status:'ok',data:{'text/plain':present}};
      return {done:Promise.resolve({content:{user_expressions:{has_scp}}})};
    }};
}

test('absent scp includes setup and import even for a plot without a literal scp call',async()=>{
  const plan=await prepareRun(kernel('False'),cells,[4]);
  assert.deepEqual(plan.indices,[1,2,3,4]);
  assert.ok(plan.warning);
  assert.deepEqual(await prepareRun(kernel('True'),cells,[4]),{indices:[4]});
});
test('failed inspection or absent setup cannot silently run a wider range',async()=>{
  await assert.rejects(prepareRun(kernel(null),cells,[3,4]),/Could not check/);
  const noImport=cells.map((c,i)=>i===2?{...c,type:'markdown'}:c);
  const plan=await prepareRun(kernel('False'),noImport,[3,4]);
  assert.deepEqual(plan.indices,[3,4]);
  assert.match(plan.warning,/import spectrochempy/);
});
test('no probe for full runs, unrelated code or another language',async()=>{
  const idle={status:'idle'};
  assert.deepEqual((await prepareRun(idle,cells,[1,2,3,4],true)).indices,[1,2,3,4]);
  assert.deepEqual((await prepareRun(idle,cells,[2,3,4])).indices,[2,3,4]);
  assert.deepEqual((await prepareRun(idle,cells.slice(3),[1])).indices,[1]);
  const other={...idle,info:Promise.resolve({language_info:{name:'julia'}})};
  assert.deepEqual((await prepareRun(other,cells,[4])).indices,[4]);
});

test('Shift+Enter checks the fit and later plots, leaving the import and text alone',()=>{
  const edited=[...cells, {type:'code',source:'pca = scp.PCA(n_components=4)'},
    {type:'markdown',source:'scp.PCA'}, {type:'code',source:''}];
  assert.deepEqual(edited.map((_,i)=>needsScpCheck(edited,i)),
    [false,false,false,true,true,true,false,false]);
  assert.equal(needsScpCheck([edited[5]],0),false);
  assert.equal(needsScpCheck([edited[1]],0),false);
});

test('unrecognized import forms and string literals leave native shortcuts available',async()=>{
  for (const source of ["print('scp.read')",'import spectrochempy as scp; print(scp.__version__)']) {
    const input=[{type:'code',source}];
    assert.equal(needsScpCheck(input,0),false);
    assert.deepEqual((await prepareRun({status:'idle'},input,[0])).indices,[0]);
  }
});
