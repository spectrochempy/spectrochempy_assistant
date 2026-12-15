import test from 'node:test';
import assert from 'node:assert/strict';
import {readHints} from '../read-hints.js';
import {suggestSteps} from '../workflow-cells.js';
import {automaticPaths,workflowPreview,executionEvidence,stepExecution,plotUpdate,alreadyLinked,notebookWorkflows,workflowLinks} from '../notebook-workflow.js';

const cells=(...sources)=>sources.map((source,i)=>({id:'c'+i,type:'code',source}));

test('group repeated fits and their plots across a multiline numeric mask',()=>{
  const input=cells(
    'spectra = scp.read_omnic("private.spg")[::5]\nspectra',
    '_ = spectra.plot()',
    'model = scp.PCA(n_components=0.999)\n_ = model.fit(spectra)',
    'Z = model.transform()\nZ',
    '_ = model.loadings[:4].plot()',
    'spectra[\n :, 882.0:1280.0\n] = scp.MASKED # band\n_ = spectra.plot()',
    'model = scp.PCA(n_components=0.999)\nmodel.fit(spectra)\nmodel.n_components',
    '_ = model.plot_score()'
  );
  const before=structuredClone(input);
  const [path]=notebookWorkflows(input);
  assert.equal(path.fits,2);
  assert.deepEqual(path.steps.map(s=>s.ids),[['c0'],['c1'],['c2'],['c3','c4'],['c5'],['c5'],['c6'],['c6','c7']]);
  assert.match(path.steps[4].text,/882\.0:1280\.0/);
  assert.match(path.steps[6].text,/Fit 2 · PCA on spectra · n_components=0.999/);
  assert.equal(JSON.stringify(path).includes('private.spg'),false);
  assert.deepEqual(input,before);
  assert.equal(alreadyLinked(path,[{id:'custom',cell_links:workflowLinks(path)}]),true);
  assert.equal(alreadyLinked(path,[{id:'custom',cell_links:{}}]),false);
});

test('data and model identity come from assignments, not guide names',()=>{
  const input=cells('A = scp.load("a.scp")','m = scp.OtherModel(rank=3)',
    'm.fit(A)','m.plot_scores()','m = scp.OtherModel(rank=4)','out = m.fit_transform(A)','out.plot()');
  const [path]=notebookWorkflows(input);
  assert.match(path.steps[1].text,/OtherModel on A · rank=3/);
  assert.match(path.steps[3].text,/OtherModel on A · rank=4/);
  assert.deepEqual(path.steps[4].ids,['c6']);
  input.splice(4,0,{id:'different',type:'code',source:'A = scp.load("b.scp")'});
  assert.deepEqual(notebookWorkflows(input).map(path=>path.fits),[1,1]);
});

test('reject ambiguous IDs and ignore prose, magics and unrelated models',()=>{
  const input=cells('A = scp.read("a")','m = scp.Model()','m.fit(A)',
    '# m.fit(A)','"""\nm.fit(A)\n"""','%%bash\nm.fit(A)','other.fit(A)','m.fit(A)');
  input.at(-1).type='markdown';
  assert.equal(notebookWorkflows(input)[0].fits,1);
  input.at(-1).type='code';
  assert.equal(notebookWorkflows(input)[0].fits,2);
  input.at(-1).id='c1';
  assert.deepEqual(notebookWorkflows(input),[]);
});

test('one fit in the compact IR gallery: namespaced read, mask, result and two plots',()=>{
  const input=cells('import spectrochempy as scp',
    'dataset = scp.omnic.read("irdata/sample.spg")[::5]\ndataset[:, 882.0:1280.0] = scp.MASKED\ndataset',
    'pca = scp.PCA(n_components=0.999)\n_ = pca.fit(dataset)\npca.result',
    '_ = pca.plot_scree()','_ = pca.plot_score()');
  assert.deepEqual(notebookWorkflows(input.slice(0,2)),[]);
  const [path]=notebookWorkflows(input);
  assert.equal(path.fits,1);
  assert.deepEqual(path.steps.map(s=>s.ids),[['c1'],['c1'],['c2'],['c2','c3','c4']]);
  assert.match(path.steps[0].text,/scp\.omnic\.read/);
  assert.match(path.steps[3].text,/2 plots/);
  const cell={type:'code',id:'c1',sharedModel:{getSource:()=>input[1].source}};
  assert.equal(suggestSteps(cell)[0].call,'scp.omnic.read(…)');
  assert.equal(readHints({model:{cells:{length:1,get:()=>cell}}})[0].path,'irdata/sample.spg');
});

test('offer only new dataset plots for an existing unambiguous gallery workflow',()=>{
  const input=cells('X = scp.read("a")','X[:, 882:1280] = scp.MASKED',
    'p = scp.PCA()','p.fit(X)','p.plot_score()');
  const [before]=notebookWorkflows(input);
  const block={id:'custom',steps:before.steps,cell_links:workflowLinks(before)};
  input.splice(2,0,{type:'code',id:'manual',source:'_ = X.plot()'});
  input.push({type:'code',id:'later',source:'ax = X.plot_stack()'});
  const [path]=notebookWorkflows(input);
  assert.deepEqual(plotUpdate(path,[block]),{block,insertions:[2,5]});
  assert.deepEqual(path.steps[2].ids,['manual']);
  assert.deepEqual(path.steps[4].ids,['c4']);
  assert.deepEqual(path.steps[5].ids,['later']);
  assert.equal(plotUpdate(path,[block,structuredClone(block)]),null);
  block.steps[0].text='Edited';
  assert.equal(plotUpdate(path,[block]),null);
});

test('execution evidence follows read, mask, fit and outputs, including independent plots',()=>{
  const input=cells('X = scp.read("a")','X[:, 882:1280] = scp.MASKED','X.plot()',
    'p = scp.PCA()','p.fit(X)','p.plot_score()','p.plot_scree()');
  const models=[1,2,3,4,5,6,null].map(executionCount=>({executionCount}));
  const status=(...ids)=>stepExecution(ids,executionEvidence(input,{get:i=>models[i]}).evidence);
  assert.equal(status('c4'),'Run recorded');
  assert.equal(status('c5','c6'),'Partial');
  assert.equal(status('c6'),'No run recorded');
  models[2].isDirty=true;
  assert.equal(status('c2'),'Edited');
  assert.equal(status('c4'),'To rerun');
  models[0].executionCount=8;
  assert.equal(status('c1'),'To rerun');
  assert.equal(status('c4'),'To rerun');
  assert.equal(status('c5','c6'),'To rerun');
  models[4].outputs={length:1,get:()=>({type:'error'})};
  assert.equal(status('c4'),'Error');
  assert.equal(status('missing'),'Check link');
  models[4].executionState='running';
  assert.equal(status('c4'),'Running');
});

test('notes are excluded from execution status and ambiguous IDs are never trusted',()=>{
  const input=cells('note','X.plot()');
  input[0].type='markdown';
  const inspect=()=>executionEvidence(input,{get:()=>({executionCount:4})}).evidence;
  assert.equal(stepExecution(['c0'],inspect()),null);
  assert.equal(stepExecution(['c0','c1'],inspect()),'Run recorded');
  input[0].id='c1';
  assert.equal(stepExecution(['c1'],inspect()),'Check link');
});

test('moving an existing step preserves coverage without duplicating the method',()=>{
  const [path]=notebookWorkflows(cells('X = scp.read("a")','X.plot()','p = scp.PCA()','p.fit(X)'));
  const links=workflowLinks(path);
  [links['step-1'],links['step-2']]=[links['step-2'],links['step-1']];
  assert.ok(alreadyLinked(path,[{id:'custom',cell_links:links}]));
});

test('saved PCA displays with a different rank flag stale code after reload, except for variance thresholds',()=>{
  const input=cells('X = scp.read("a")','m = scp.PCA(n_components=3)\nm.fit(X)\nm.result','m.plot_score()');
  const models={get:i=>({executionCount:i+1,outputs:{length:i===1?1:0,get:()=>({data:{
    'text/plain':'AnalysisResult\n  estimator: PCA\n  parameters:\n      n_components: 4\n      standardized: False'
  }})}})};
  const check=()=>[...executionEvidence(input,models).evidence.values()];
  assert.deepEqual(check(),['Run recorded','Edited','To rerun']);
  input[1].source=input[1].source.replace('=3','=0.999');
  assert.deepEqual(check(),['Run recorded','Run recorded','Run recorded']);
});

test('follow transformed spectra into an unknown plugin and retain actual input names',()=>{
  const input=cells('X = scp.read("file")','b = scp.Baseline(order=2)','b.fit(X)',
    'clean = b.transform()', 'm = scp.future.Plugin(rank=4, reg=[-4, -1, 1])',
    'm.fit(clean, Y)', 'm.result', 'm.result.f[0].plot_contour()');
  const [path]=notebookWorkflows(input);
  assert.equal(path.fits,2);
  assert.deepEqual(path.steps.map(s=>s.ids),[['c0'],['c1','c2'],['c3'],['c4','c5'],['c6','c7']]);
  assert.equal(path.steps[3].text,'Fit 2 · future.Plugin on clean · rank=4, reg=[-4, -1, 1]');
  assert.equal(path.steps[4].plots,1);
});

test('same-name fit_transform reads its previous binding, reassignment starts a new path',()=>{
  const paths=notebookWorkflows(cells('X = scp.load("x")','b = scp.FilterModel()',
    'X = b.fit_transform(X)','m = scp.PCA(n_components=2)','m.fit(X)',
    'X = make_other_data()','m.fit(X)'));
  assert.deepEqual(paths.map(p=>p.fits),[2,1]);
  assert.deepEqual(paths[1].steps[0].ids,['c5']);
  assert.equal(paths[1].steps[0].text,'Input X · last assignment');
});

test('synthetic plugin inputs need a visible assignment and no registered reader',()=>{
  const input=cells('dataset = simulate()', 'model = scp.tensor.CP(n_components=1)',
    '_ = model.fit(dataset)', 'model.result','reconstructed = model.inverse_transform()');
  assert.deepEqual(notebookWorkflows(input)[0].steps.map(s=>s.ids),[['c0'],['c1','c2'],['c3','c4']]);
  assert.deepEqual(notebookWorkflows(input.slice(1)),[]);
  input[1].source='model = other.tensor.CP(n_components=1)';
  assert.deepEqual(notebookWorkflows(input),[]);
});

test('do not expose string contents or manufacture keyword options from strings',()=>{
  const [path]=notebookWorkflows(cells('X = scp.read("x")',
    'm = scp.plugin.Model(path="private, rank=345, more", tol=1e-4, mode=mode, enabled=True)','m.fit(X)'));
  assert.equal(path.steps[1].text,'Fit 1 · plugin.Model on X · tol=1e-4, enabled=True');
});

test('do not trace a different input back to the training dataset',()=>{
  const analyze=(...extra)=>notebookWorkflows(cells('X = scp.read("train")',
    'b = scp.Baseline()', 'b.fit(X)', ...extra, 'm = scp.PCA()', 'm.fit(clean)'));
  assert.equal(analyze('clean = b.transform(X)')[0].fits,2);
  for (const paths of [analyze('Y = scp.read("test")','clean = b.transform(Y)'),
      analyze('X = scp.read("test")','clean = b.transform(X)')]) {
    assert.deepEqual(paths.map(p=>p.fits),[1,1]);
    assert.equal(paths[1].steps[0].text,'Input clean · last assignment');
  }
});

test('FTIR preview names PCA before execution and preserves the detailed workflow',()=>{
  const [path]=notebookWorkflows(cells(
    'import spectrochempy as scp',
    "spectra = scp.read_jcamp('data/demo-ftir.jdx')\nspectra",
    '_ = spectra.plot()',
    'pca = scp.PCA(n_components=2)\n_ = pca.fit(spectra)\npca.result',
    '_ = pca.plot_scree()', '_ = pca.plot_score()'
  ));
  const before=structuredClone(path);
  assert.deepEqual(workflowPreview(path),{title:'PCA analysis',labels:[
    'Read spectra','Plot spectra','Fit PCA · 2 components','Inspect results · 2 plots'
  ]});
  assert.deepEqual(path,before);
});

test('preview distinguishes repeated fits, thresholds and other estimators',()=>{
  const steps=['Fit 1 · PCA on X · n_components=0.999','Fit 2 · PCA on X · n_components=1',
    'Fit 3 · EFA on X · n_components=2, cutoff=None','Inspect fit 3 · 1 plot'].map(text=>({text}));
  assert.deepEqual(workflowPreview({fits:3,steps}),{title:'PCA + EFA analysis',labels:[
    'Fit 1 · PCA · n_components=0.999','Fit 2 · PCA · 1 component',
    'Fit 3 · EFA · n_components=2, cutoff=None','Inspect fit 3 · 1 plot'
  ]});
});

test('automatic linking needs an independently recognized fit and a unique set of cells',()=>{
  const input=cells('X = scp.read("a")','m = scp.PCA()','m.fit(X)','m.plot_score()');
  const [path]=notebookWorkflows(input);
  const analysis={operations:[],fits:[{index:2,method:'PCA',constructor:1}]};
  const detect=(state={},paths=[path],a=analysis)=>automaticPaths(paths,{guides:[],...state},a);
  assert.deepEqual(detect().map(e=>e.path),[path]);
  assert.deepEqual(detect({manualWorkflow:true}),[]);
  assert.deepEqual(detect({excludedCells:['c2']}),[]);
  assert.deepEqual(detect({},[path],{}),[]);
  assert.deepEqual(detect({},[path],{operations:[],fits:[]}),[]);
  assert.deepEqual(detect({},[path,structuredClone(path)]),[]);
  assert.deepEqual(detect({guides:[{id:'custom',cell_links:workflowLinks(path),steps:path.steps}]}),[]);
  assert.deepEqual(detect({guides:[{id:'manual',cell_links:{'step-0':['c0']}}]}),[]);
  assert.deepEqual(detect({guides:Array(8).fill({id:'manual'})}),[]);
});

test('only insert a new dataset plot if links and existing steps still match',()=>{
  const input=cells('X = scp.read("a")','m = scp.PCA()','m.fit(X)','m.plot_score()');
  const [path]=notebookWorkflows(input);
  const block={id:'custom',title:'My title',steps:path.steps.map(s=>({text:s.text,enabled:true})),cell_links:workflowLinks(path)};
  input.push({type:'code',id:'plot',source:'X.plot()'});
  const detect=()=>automaticPaths(notebookWorkflows(input),{guides:[block]},
    {operations:[],fits:[{index:2,method:'PCA',constructor:1}]});
  assert.equal(detect()[0].update.block,block);
  assert.equal(block.title,'My title');
  block.steps[0].enabled=false;
  assert.deepEqual(detect(),[]);
  block.steps[0]={text:'Manually edited',enabled:true};
  assert.deepEqual(detect(),[]);
});

test('independent NMR paths are eligible but isolated plots need review',()=>{
  const path={title:'NMR processing',fits:0,steps:[{text:'Process',ids:['fid']}]};
  const plot={title:'Visualization',fits:0,steps:[{text:'Plot',ids:['view']}]};
  assert.deepEqual(automaticPaths([path,plot],{guides:[]},{fits:[],operations:[]}).map(e=>e.path),[path]);
});
