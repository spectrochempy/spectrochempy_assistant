import {test} from 'node:test';
import assert from 'node:assert/strict';
import {ActiveGuides, inspectDatasets} from '../active-context.js';
test('guides compose with editable steps and stay scoped to study',()=>{
  const state=new ActiveGuides();
  state.add('one',{id:'read',title:'Read',steps:['load','display']});
  state.add('one',{id:'fft',title:'FFT',steps:['reuse raw','transform']});
  state.forStudy('one').guides[1].steps[0].enabled=false;
  state.move('one','fft',-1);
  assert.deepEqual(state.forStudy('one').guides.map(g=>g.id),['fft','read']);
  assert.equal(state.forStudy('one').guides[0].steps[0].enabled,false);
  assert.deepEqual(state.forStudy('two').guides,[]);
  state.remove('one','read');assert.equal(state.forStudy('one').guides.length,1);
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
  await unavailable.load('one',{});
  await assert.rejects(unavailable.flush('one'),/damaged file/);
  const store=new StudyContextPersistence(async()=>({revision:2,guides:[],selected_dataset:null}),async()=>{throw Error('another window');});
  const state={};await store.load('one',state);
  store.changed('one',state);
  await assert.rejects(store.flush('one'),/another window/);
  assert.match(store.entries.get('one').message,/not saved/);
});
