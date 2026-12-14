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
  assert.equal(result.length,1);
  assert.match(result[0].steps[1].text,/on X/);
  assert.match(result[0].steps[3].text,/on Y, X/);
  assert.deepEqual(result[0].steps.map(s=>s.ids),[['0'],['2','3'],['1'],['2','3'],['4']]);
});

test('a later sliced fit owns its plot',()=>{
  const cells=['X = scp.read("a")','m = scp.PCA()','m.fit(X)','m.fit(X[:5])','m.plot_score()']
    .map((source,id)=>({type:'code',source,id:String(id)}));
  const result=withAnalysis(notebookWorkflows(cells),cells,[2,3].map(index=>({
    index,constructor:1,method:'PCA',inputs:[['X',0]],inspect:index===3?[4]:[]})));
  assert.deepEqual(result.flatMap(r=>r.steps.filter(s=>s.ids.includes('4')).map(s=>s.text)),['Inspect fit 2']);
});

test('both chained methods in the same cell are reviewed together',()=>{
  const [path]=withAnalysis([], [{id:'a'},{id:'b'}],['SIMPLISMA','MCRALS'].map(method=>({
    index:1,constructor:1,method,inputs:[['X',0]],inspect:[]})));
  assert.equal(path.fits,2);
  assert.deepEqual(path.steps.map(s=>s.text),['Input X · last assignment','Fit 1 · SIMPLISMA on X','Fit 2 · MCRALS on X']);
});

test('shared-cell methods leave a separate linked PCA workflow unchanged',()=>{
  const cells=['X = scp.read("a")','X[0] = scp.MASKED','X.plot()','m = scp.PCA(n_components=2)',
    'm.fit(X)','m.plot_score()','Y = scp.read("b")','s = scp.SIMPLISMA().fit(Y)\nr = scp.MCRALS().fit(Y,s)']
    .map((source,id)=>({type:'code',source,id:String(id)}));
  const local=notebookWorkflows(cells);
  const result=withAnalysis(local,cells,[{index:4,constructor:3,method:'PCA',inputs:[['X',0]],inspect:[5]},
    ...['SIMPLISMA','MCRALS'].map(method=>({index:7,constructor:7,method,inputs:[['Y',6]],inspect:[]}))]);
  assert.equal(result.length,2);
  assert.deepEqual(result[0],local[0]);
  assert.equal(result[1].fits,2);
});

test('display after fit and retained fits use the actual call index',()=>{
  const cells=['X = scp.read("a")','m = scp.PCA()','m.fit(X)','X','m.fit(X[:5])','n = scp.PLS()','n.fit(X,y)','n.predict(X)']
    .map((source,id)=>({type:'code',source,id:String(id)}));
  const fits=[2,4,6].map(index=>({index,constructor:index===6?5:1,method:index===6?'PLS':'PCA',inputs:[['X',0]],inspect:[]}));
  const first=cells.slice(0,4);
  assert.equal(withAnalysis(notebookWorkflows(first),first,fits.slice(0,1)).length,1);
  const paths=withAnalysis(notebookWorkflows(cells),cells,fits);
  assert.equal(paths.length,2);
  assert.equal(paths[0].steps[1].text,'Fit 1 · PLS on X');
});

test('unambiguous repeated fits retain the mask, options and plots',()=>{
  const cells=['X = scp.read("a")','X[0] = scp.MASKED','m = scp.PCA(n_components=2)',
    'm.fit(X)','m.plot_score()','m.fit(X)','m.plot_score()']
    .map((source,id)=>({type:'code',source,id:String(id)}));
  const local=notebookWorkflows(cells);
  const fits=[3,5].map(index=>({index,constructor:2,method:'PCA',inputs:[['X',0]],inspect:[index+1]}));
  assert.deepEqual(withAnalysis(local,cells,fits),local);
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
