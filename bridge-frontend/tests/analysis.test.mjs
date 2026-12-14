import test from 'node:test';
import assert from 'node:assert/strict';
import {withAnalysis,notebookWorkflows} from '../notebook-workflow.js';

test('merge only missing fits and preserve plot links',()=>{
  const cells=['X = scp.read("a")','m = scp.PCA()','m.fit(X)','m.plot_score()','n = scp.New()','n.fit(X[:5])']
    .map((source,id)=>({type:'code',source,id:String(id)}));
  const result=withAnalysis(notebookWorkflows(cells),cells,[
    {index:2,constructor:1,method:'PCA',inputs:[['X',0]],inspect:[3]},
    {index:5,constructor:4,method:'New',inputs:[['X',0]],inspect:[]}
  ]);
  assert.equal(result.length,2);
  assert.deepEqual(result[1].steps.map(s=>s.ids),[['0'],['4','5']]);
});

test('different fits in a shared cell and additional targets stay visible',()=>{
  const cells=['X = scp.read("a")','Y = scp.read("b")','m = scp.New()','m.fit(X[:5])\nm.fit(Y, X)','m.predict(Y)']
    .map((source,id)=>({type:'code',source,id:String(id)}));
  const fits=[{simple:false,index:3,constructor:2,method:'New',inputs:[['X',0]],inspect:[]},
    {simple:true,index:3,constructor:2,method:'New',inputs:[['Y',1],['X',0]],inspect:[4]}];
  const result=withAnalysis(notebookWorkflows(cells),cells,fits);
  assert.equal(result.length,2);
  assert.match(result[1].steps.at(-1).text,/on X/);
  assert.deepEqual(result[0].steps.map(s=>s.ids),[['1'],['0'],['2','3'],['4']]);
});

import {modelSummary} from '../notebook-run.js';

test('model capture uses a silent expression with name data only',async()=>{
  const kernel={info:{language_info:{name:'python'}},requestExecute(options){
    assert.equal(options.silent,true);
    assert.equal(options.store_history,false);
    assert.ok(options.user_expressions.models.endsWith('globals(),[["foo",0]])'));
    return {done:{content:{user_expressions:{models:{data:{'application/json':{summary:'summary'}}}}}}};
  }};
  assert.equal(await modelSummary(kernel,[{variable:'foo'},{variable:'bar()'}]),'summary');
  assert.equal(await modelSummary(kernel,[{variable:'bar()'}]),'');
});
