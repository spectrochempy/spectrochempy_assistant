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
