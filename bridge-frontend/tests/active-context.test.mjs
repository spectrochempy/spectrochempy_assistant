import {test} from 'node:test';
import assert from 'node:assert/strict';
import {ActiveGuides, inspectDatasets} from '../active-context.js';
test('guides compose with editable steps and stay scoped to study',()=>{
  const state=new ActiveGuides();
  state.add('one',{id:'read',title:'Read',steps:['load','display']});
  state.add('one',{id:'fft',title:'FFT',steps:['reuse raw','transform']});
  state.forStudy('one').guides[1].steps[0].enabled=false;
  state.move('one',state.forStudy('one').guides[1].instance,-1);
  assert.deepEqual(state.forStudy('one').guides.map(g=>g.id),['fft','read']);
  assert.equal(state.forStudy('one').guides[0].steps[0].enabled,false);
  assert.deepEqual(state.forStudy('two').guides,[]);
  state.remove('one',state.forStudy('one').guides[1].instance);assert.equal(state.forStudy('one').guides.length,1);
});
test('inspection uses only an expression and detects a restart',async()=>{
  let request;
  const kernel={id:'a',status:'idle',requestExecute:value=>{request=value;return {done:Promise.resolve({content:{user_expressions:{scpy_context:{status:'ok',data:{'application/json':{objects:[{name:'fid',identity:'123'}]}}}}}})};}};
  const widget={sessionContext:{session:{kernel}}};
  const result=await inspectDatasets(widget);
  assert.equal(result.objects[0].name,'fid');assert.equal(request.code,'');assert.equal(request.store_history,false);
  assert.equal(request.silent,true);
  kernel.requestExecute=()=>{widget.sessionContext.session.kernel={id:'b'};return {done:Promise.resolve({})};};
  await assert.rejects(inspectDatasets(widget),/kernel changed/);
});
test('busy and absent kernels are not treated as loaded or executed',async()=>{
  assert.equal((await inspectDatasets(null)).status,'not_connected');
  const widget={sessionContext:{session:{kernel:{id:'a',status:'busy',requestExecute:()=>assert.fail('busy kernel executed')}}}};
  assert.deepEqual((await inspectDatasets(widget)).objects,[]);
});

test('unique source match is automatic, ambiguity is non-modal, explicit live choice is retained',async()=>{
  const {resolveDataset}=await import('../active-context.js');
  const state={};
  const fid={name:'fid',identity:'1'}, spectrum={name:'spectrum',identity:'2'};
  const kernel={id:'a',status:'idle',objects:[fid,spectrum],matches:['fid']};
  await resolveDataset(state,kernel,'/data/1');
  assert.equal(state.datasetVariable,'fid');
  await resolveDataset(state,{...kernel,matches:['fid','spectrum']},'/data/2',()=>assert.fail('automatic dialog'));
  assert.equal(state.datasetVariable,null);
  assert.deepEqual(state.datasetCandidates,['fid','spectrum']);
  state.datasetChoice={source:'/data/2',kernel:'a',name:'spectrum',identity:'2'};
  await resolveDataset(state,{...kernel,matches:['fid','spectrum']},'/data/2');
  assert.equal(state.datasetVariable,'spectrum');
  await resolveDataset(state,{...kernel,id:'b',matches:[]},'/data/2');
  assert.equal(state.datasetVariable,null);
});

test('source matching resolves linked folders, FID acquisition parents, series and unrelated data',async()=>{
  const {datasetExpression}=await import('../active-context.js');
  const {spawnSync}=await import('node:child_process');
  const script=`import pathlib, tempfile, json
from IPython.display import JSON
class NDDataset:
 shape=(8,)
 dims=['x']
 units='a.u.'
 def __init__(self, path): self.filename=path
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)
 acquisition=root/'series'/'1'; acquisition.mkdir(parents=True)
 (acquisition/'fid').touch()
 link=root/'linked'; link.symlink_to(acquisition, target_is_directory=True)
 fid=NDDataset(root)
 fid.meta={'pathname':str(acquisition/'fid')}
 other=NDDataset(root/'other')
 expressions=json.loads(__import__('sys').stdin.read())
 for template in expressions:
  expression=template.replace('SOURCE_ROOT', str(root))
  print(json.dumps(eval(expression).data['matches']))
`;
  const expressions=['SOURCE_ROOT/linked/fid','SOURCE_ROOT/linked','SOURCE_ROOT/series','SOURCE_ROOT/unrelated'].map(datasetExpression);
  const result=spawnSync('python',['-c',script],{input:JSON.stringify(expressions),encoding:'utf8'});
  assert.equal(result.status,0,result.stderr);
  assert.deepEqual(result.stdout.trim().split('\n').map(JSON.parse),[['fid'],['fid'],['fid'],[]]);
});

test('persistent context restores steps and source, never a kernel variable or identity',async()=>{
  const {StudyContextPersistence}=await import('../active-context.js');
  let disk={revision:0,guides:[],selected_dataset:null};
  const write=async(_,value)=>{disk={...value,revision:disk.revision+1};return disk;};
  const initial={guides:[]};
  const store=new StudyContextPersistence(async()=>disk,write);
  await store.load('one',initial);
  initial.guides=[{id:'nmr-open',steps:[{text:'Preserve raw',enabled:false}]}];
  initial.selectedDataset={path:'studies/one/data/acquisition'};
  initial.datasetVariable='fid';initial.datasetChoice={kernel:'old',identity:'123'};
  store.changed('one',initial);await store.flush('one');
  assert.equal(disk.datasetVariable,undefined);assert.equal(disk.datasetChoice,undefined);
  const restored={};
  await new StudyContextPersistence(async()=>disk,write).load('one',restored);
  assert.deepEqual(restored.guides,initial.guides);
  assert.deepEqual(restored.selectedDataset,initial.selectedDataset);
  assert.equal(restored.datasetVariable,null);assert.equal(restored.datasetChoice,null);
});

test('restore and save failures stay visible and block context use',async()=>{
  const {StudyContextPersistence}=await import('../active-context.js');
  const unavailable=new StudyContextPersistence(async()=>{throw Error('damaged file');},()=>assert.fail('should not write'));
  assert.equal(unavailable.canOrganize('one'),false);
  await unavailable.load('one',{});
  assert.equal(unavailable.canOrganize('one'),false);
  await assert.rejects(unavailable.verifyLayoutContext('one'),/damaged file/);
  await assert.rejects(unavailable.flush('one'),/damaged file/);
  const store=new StudyContextPersistence(async()=>({revision:2,guides:[],selected_dataset:null}),async()=>{throw Error('another window');});
  const state={};await store.load('one',state);
  store.changed('one',state);
  await assert.rejects(store.flush('one'),/another window/);
  assert.equal(store.canOrganize('one'),false);
  assert.match(store.entries.get('one').message,/not saved/);
});

test('a study focus can change guides without resetting adaptations or another study', async () => {
  const {contextSnapshot} = await import('../active-context.js');
  const plans = new ActiveGuides();
  const read = {id:'nmr-open', title:'Read', steps:['Inspect the file']};
  const process = {id:'nmr-fid1d', title:'Process', steps:['Read', 'Transform']};
  plans.add('one', read, 'plot');
  plans.add('two', read, 'inspect');
  plans.add('one', process);
  const study = plans.forStudy('one');
  study.guides[1].steps[0] = {enabled:false, text:'Keep the original FID'};
  const before = contextSnapshot(study);
  plans.add('one', process, 'phase');
  const snapshot = contextSnapshot(study);
  assert.deepEqual(snapshot.guides.map(item => item.target), [undefined,'phase']);
  assert.deepEqual(snapshot.guides[1].steps, before.guides[1].steps);
  plans.move('one', study.guides[1].instance, -1);
  assert.equal(contextSnapshot(study).guides[0].target, 'phase');
  plans.clearTarget('one');
  assert.equal(contextSnapshot(study).guides[0].target, undefined);
  assert.deepEqual(contextSnapshot(study).guides[0], before.guides[1]);
  assert.equal(plans.forStudy('two').guides[0].target, 'inspect');
  plans.add('one', process, 'transform');
  plans.remove('one', study.guides[0].instance);
  assert.equal(study.guides.some(item => item.target), false);
});

test('repeat a method independently and keep focus on a moved custom step', async () => {
  const {blockKey, contextSnapshot, editSteps} = await import('../active-context.js');
  const plans = new ActiveGuides();
  const pca = {id:'general-pca', title:'PCA', steps:['Inspect', 'Fit']};
  const first = plans.append('one', pca);
  plans.append('one', {id:'general-pls', title:'PLS', steps:['Validate']});
  const repeat = plans.append('one', pca);
  repeat.steps[1].text = 'Fit again';
  assert.equal(first.steps[1].text, 'Fit');
  plans.focus('one', repeat, 'step-1');
  editSteps(repeat, steps => steps.reverse());
  plans.move('one',blockKey(repeat),-1);
  const saved = contextSnapshot(plans.forStudy('one'));
  assert.equal(saved.guides[1].instance, repeat.instance);
  assert.equal(saved.guides[1].target, 'step-0');
  editSteps(repeat, steps => steps.shift());
  assert.equal(repeat.target, undefined);
  plans.remove('one',blockKey(first));
  assert.equal(plans.forStudy('one').guides[0],repeat);
});

test('a removed workflow occurrence does not donate its trial links to a new one',()=>{
  const plans = new ActiveGuides();
  const method = {id:'general-mcr',title:'MCR-ALS',steps:['Fit']};
  const first = plans.append('one',method);
  assert.ok(first.instance);
  plans.remove('one',first.instance);
  const replacement = plans.append('one',method);
  assert.notEqual(first.instance,replacement.instance);
});

test('progress follows unchanged instructions only and saved snapshots stay independent',async()=>{
  const {contextSnapshot,editSteps}=await import('../active-context.js');
  const plan=new ActiveGuides();
  const block=plan.append('study',{id:'custom',title:'Review',steps:['Inspect','Plot']});
  block.progress={'step-0':'done','step-1':'skipped'};
  const saved=contextSnapshot(plan.forStudy('study'));
  editSteps(block,steps=>steps.reverse());
  assert.deepEqual(block.progress,{'step-1':'done','step-0':'skipped'});
  editSteps(block,steps=>{steps[0].text='Fit';});
  assert.deepEqual(block.progress,{'step-1':'done'});
  editSteps(block,steps=>steps.pop());
  assert.equal(contextSnapshot(plan.forStudy('study')).guides[0].progress,undefined);
  assert.deepEqual(saved.guides[0].progress,{'step-0':'done','step-1':'skipped'});
});

test('marked NMR shortcuts remain accessible after edits and deselection',async()=>{
  const {workflowChoices,editSteps,contextSnapshot}=await import('../active-context.js');
  const source={id:'nmr-open',title:'Open',steps:['Check files','Keep raw data']};
  const targets=Object.fromEntries(['read','inspect','plot'].map(label=>[label,{guide:source.id,label}]));
  const plan=new ActiveGuides();
  const block=plan.append('study',source);
  const keys=()=>workflowChoices(contextSnapshot(plan.forStudy('study')).guides[0],source,targets)
    .choices.map(([key])=>key);
  assert.deepEqual(keys(),['read','inspect','plot']);
  plan.focus('study',block,'inspect');
  block.progress={read:'done',inspect:'skipped'};
  editSteps(block,steps=>steps.push({text:'Custom',enabled:false}));
  plan.clearTarget('study');
  assert.deepEqual(keys(),['step-0','step-1','read','inspect']);
  plan.focus('study',block,'read');
  delete block.progress.read;
  assert.ok(keys().includes('read'));
  plan.clearTarget('study');
  assert.deepEqual(keys(),['step-0','step-1','inspect']);
});

test('returning to a new study waits for the pending context restore',async()=>{
  const {StudyContextPersistence}=await import('../active-context.js');
  let done, requests=0, ready=false;
  const store=new StudyContextPersistence(()=>{requests++;return new Promise(resolve=>{done=resolve;});});
  const state={};
  const first=store.load('new',state);
  const next=store.load('new',state).then(()=>{ready=true;});
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(ready,false);
  done({revision:2,guides:[],selected_dataset:null});
  await Promise.all([first,next]);
  assert.equal(requests,1);
  assert.equal(store.entries.get('new').loaded,true);
});

test('method drafts isolate edits, position, bookmarks and removal until applied', async () => {
  const {editSteps} = await import('../active-context.js');
  const saves = [];
  const plans = new ActiveGuides((_,state)=>saves.push(structuredClone(state.guides)));
  const guides = plans.forStudy('study').guides;
  const block = {id:'custom', instance:'one', title:'EFA', target:'step-0',
    steps:[{text:'Fit',enabled:true},{text:'Plot',enabled:true}],
    cell_links:{'step-0':['cell']},progress:{'step-0':'done'}};
  guides.push(block,{id:'custom',instance:'two',steps:[]});
  const initial = structuredClone(guides);
  const draft = plans.editMethod('study',block);
  draft.guide.title = 'New';
  draft.position = 1;
  editSteps(draft.guide, steps=>steps.reverse());
  draft.remove = true;
  assert.deepEqual(guides,initial);
  assert.equal(saves.length,0);
  assert.deepEqual(plans.editMethod('study',block).guide,initial[0]);
  draft.remove = false;
  assert.equal(draft.apply(),true);
  assert.equal(saves.length,1);
  assert.equal(guides[1].title,'New');
  assert.equal(guides[1].target,'step-1');
  assert.deepEqual(guides[1].cell_links,{'step-1':['cell']});
  assert.deepEqual(guides[1].progress,{'step-1':'done'});
  const removal = plans.editMethod('study',guides[1]);
  removal.remove = true;
  assert.equal(removal.apply(),true);
  assert.deepEqual(guides,[initial[1]]);
  assert.equal(saves.length,2);
});

test('applying a stale draft cannot overwrite newer workflow changes',()=>{
  const plans = new ActiveGuides();
  const block = plans.append('study',{id:'custom',title:'Original',steps:['Inspect']});
  const draft = plans.editMethod('study',block);
  draft.guide.title = 'Draft';
  block.title = 'Updated elsewhere';
  assert.equal(draft.apply(),false);
  assert.equal(plans.forStudy('study').guides[0].title,'Updated elsewhere');
});

test('cancel and apply preserve unsaved import controls across method reordering',()=>{
  const plans = new ActiveGuides();
  const block = plans.append('study',{id:'import',title:'Import',steps:['Read']});
  plans.append('study',{id:'custom',title:'Analysis',steps:['Fit']});
  const settings = {path:'/data/first.spa',reader:'omnic',variable:'X',filename:'first.scp'};
  const drafts = new WeakMap([[block,settings]]);
  const {guides} = plans.forStudy('study');
  block.target = 'step-0';
  const cancelled = plans.editMethod('study',block);
  cancelled.position = 1;
  delete cancelled.guide.target;
  assert.equal(drafts.get(guides[0]),settings);
  assert.equal(block.target,'step-0');
  const move = plans.editMethod('study',block);
  move.position = 1;
  delete move.guide.target;
  assert.equal(move.apply(),true);
  assert.equal(drafts.get(guides[1]),settings);
  assert.equal(Object.hasOwn(guides[1],'target'),false);
});

test('editing a generated fit keeps links but ends automatic label updates',async()=>{
  const {contextSnapshot,editSteps}=await import('../active-context.js');
  const step={text:'Fit 1 · PLSRegression on X, y · n_components=4',enabled:true,generated_fit:true};
  const block={id:'custom',steps:[step],cell_links:{'step-0':['fit']}};
  const snapshot=()=>contextSnapshot({guides:[block]}).guides[0];
  const {workflowStepLabel}=await import('../pca-branch.js');
  const fits=new Map([['step-0',{text:'Fit 1 · PLSRegression on X, y · n_components=5'}]]);
  const display=guide=>workflowStepLabel(guide,'step-0',guide.steps[0].text,fits);
  assert.equal(display(snapshot()),fits.get('step-0').text);
  assert.equal(snapshot().steps[0].generated_fit,true);
  editSteps(block,steps=>{steps[0].text='Fit 1 · PLSRegression on X, y · calibration=2026';});
  assert.equal(snapshot().steps[0].generated_fit,undefined);
  assert.equal(display(block),'Fit 1 · PLSRegression on X, y · calibration=2026');
  assert.equal(display(structuredClone(snapshot())),display(block));
  assert.deepEqual(snapshot().cell_links,{'step-0':['fit']});
});

test('a reset stays manual after reloading the study',async()=>{
  const {contextSnapshot,StudyContextPersistence}=await import('../active-context.js');
  const saved=contextSnapshot({guides:[],manualWorkflow:true,excludedCells:['a']});
  const state={};
  await new StudyContextPersistence(async()=>saved,()=>assert.fail()).load('one',state);
  assert.equal(state.manualWorkflow,true);
  assert.deepEqual(state.excludedCells,['a']);
  state.manualWorkflow=false;
  assert.equal(contextSnapshot(state).manual_workflow,undefined);
});

test('layout changes require a loaded context at the same revision after backup',async()=>{
  const {StudyContextPersistence}=await import('../active-context.js');
  const disk={guides:[],revision:3};
  const store=new StudyContextPersistence(async()=>disk,()=>assert.fail());
  await store.load('one',{});
  assert.equal(store.canOrganize('one'),true);
  await store.verifyLayoutContext('one');
  disk.revision++;
  await assert.rejects(store.verifyLayoutContext('one'),/context changed/);
});
