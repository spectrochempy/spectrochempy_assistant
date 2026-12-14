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

import {analyzedPaths,workflowPreview,alreadyLinked,workflowLinks} from '../notebook-workflow.js';
import {currentFits} from '../pca-branch.js';

const notebook=(...sources)=>sources.map((source,i)=>({type:'code',id:'c'+i,source}));
const op=(index,parents,calls,extra={})=>({index,parents,calls,plots:0,...extra});

test('processing without fit keeps the NMR chain together and separate from another reader',()=>{
  const cells=notebook('x=scp.nmr.read("fid")','z=x.sp()','z.plot()','y=scp.read("ir")','y.plot()');
  const analysis={operations:[
    op(0,[],['read'],{reader:'x',output:'x',nmr:true}),op(1,[0],['sp'],{output:'z'}),
    op(2,[1],['plot'],{plots:1}),op(3,[],['read'],{reader:'y',output:'y'}),op(4,[3],['plot'],{plots:1})
  ]};
  const paths=analyzedPaths(cells,analysis);
  assert.equal(paths.length,2);
  assert.deepEqual(workflowPreview(paths[0]),{title:'NMR processing',labels:['Read x','sp → z','Plot']});
  assert.deepEqual(paths[1].steps.map(s=>s.ids),[['c3'],['c4']]);
  assert.ok(alreadyLinked(paths[0],[{id:'custom',cell_links:workflowLinks(paths[0])}]));
  cells[1].id=cells[0].id;
  assert.deepEqual(analyzedPaths(cells,analysis),[]);
});

test('a joint plot and the fit method plot belong to the MCRALS display',()=>{
  const cells=notebook('X=data[0]\nguess=data[1]','m=scp.MCRALS()\nm.fit(X,guess)\nm.result',
    'scp.multiplot([m.C.T,m.St])','m.plot_merit()');
  const [path]=analyzedPaths(cells,{
    fits:[{index:1,constructor:1,method:'MCRALS',inputs:[['X',0],['guess',0]],inspect:[1,3]}],
    operations:[op(1,[0],['MCRALS','fit']),op(2,[1],['multiplot'],{plots:1}),op(3,[1],['plot_merit'],{plots:1})]
  });
  assert.deepEqual(workflowPreview(path).labels,['Input X, guess','Fit MCRALS','Inspect results · 2 plots']);
  assert.deepEqual(path.steps.at(-1).ids,['c1','c2','c3']);
});

test('sliced PLS updates numeric parameters only on the linked model, keeping a manual label',()=>{
  const cells=notebook('X=data[0]\ny=data[1]','m=scp.PLSRegression(n_components=4)','m.fit(X[:57],y[:57])');
  const paths=analyzedPaths(cells,{fits:[{index:2,constructor:1,simple:false,method:'PLSRegression',
    inputs:[['X',0],['y',0]],inspect:[],options:'n_components=4'}]});
  const block={steps:[{text:'Fit 1 · PLSRegression on X, y · n_components=5',enabled:true}],
    cell_links:{'step-0':['c1','c2']}};
  assert.equal(currentFits({paths},block).get('step-0').text,'Fit 1 · PLSRegression on X, y · n_components=4');
  block.steps[0].text='Fit 1 · PLSRegression on X, y · calibration';
  assert.equal(currentFits({paths},block).size,0);
});

test('a new fit on a different input cannot claim a previous indirect plot',()=>{
  const cells=notebook('X=scp.read("ir")','m=scp.New()\nm.fit(X)','p=m.result.scores',
    'Y=scp.read("other")','n=scp.New()\nn.fit(Y)','p.T.plot()');
  const fits=[1,4].map((index,n)=>({index,constructor:index,method:'New',inputs:[[n?'Y':'X',index-1]],inspect:[]}));
  const operations=[op(0,[],['read']),op(1,[0],['fit']),op(2,[1],[],{output:'p'}),
    op(3,[],['read']),op(4,[3],['fit']),op(5,[2],['plot'],{plots:1})];
  const paths=analyzedPaths(cells,{fits,operations});
  assert.deepEqual(paths.map(p=>p.steps.some(s=>s.ids.includes('c5'))),[true,false]);
});

test('formatting a fit plot in another cell never adds an empty step',()=>{
  const cells=notebook('X=data','m=scp.PCA()\nm.fit(X)','ax=m.plot_scores()','ax.set_title("scores")');
  const [path]=analyzedPaths(cells,{
    fits:[{index:1,constructor:1,method:'PCA',inputs:[['X',0]],inspect:[2]}],
    operations:[op(1,[0],['PCA','fit']),op(2,[1],['plot_scores'],{plots:1,output:'ax'}),
      op(3,[2],['set_title'])]
  });
  assert.ok(path.steps.some(s=>s.ids.includes('c2')));
  assert.ok(path.steps.every(s=>s.text.trim() && !s.ids.includes('c3')));
});
