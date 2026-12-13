import {test} from 'node:test';
import assert from 'node:assert/strict';
import {projectAction, validProject} from '../study-project.js';

test('project transfers are explicit, scoped and leave notebook history untouched', async () => {
  let message;
  const kernel = {id:'one',status:'idle',requestExecute:value=>{
    message=value;
    return {done:Promise.resolve({content:{user_expressions:{
      scpy_project:{status:'ok',data:{'application/json':{variable:'restored_X'}}}
    }}})};
  }};
  const widget={sessionContext:{session:{kernel}}};
  const request = {action:'restore',key:'v001_X',workspace:'C:\\User\'s "Work"\\études'};
  await assert.rejects(projectAction(widget,'other',request),/idle kernel/);
  kernel.status='busy';
  await assert.rejects(projectAction(widget,'one',request),/idle kernel/);
  assert.equal(message,undefined);
  kernel.status='idle';
  assert.deepEqual(await projectAction(widget,'one',request),{variable:'restored_X'});
  assert.equal(message.code,'');
  assert.equal(message.store_history,false);
  assert.equal(message.silent,true);
  assert.ok(message.user_expressions.scpy_project.includes(JSON.stringify(JSON.stringify(request))));
});

test('project transfer reports a stale kernel and rejects a failed integrity check', async () => {
  const kernel = {id:'one',status:'idle'};
  const widget={sessionContext:{session:{kernel}}};
  kernel.requestExecute=()=>({done:Promise.resolve({content:{user_expressions:{
    scpy_project:{status:'error',evalue:'Project file changed.'}
  }}})});
  await assert.rejects(projectAction(widget,'one',{}),/Project file changed/);
  kernel.requestExecute=()=>{
    widget.sessionContext.session.kernel = {id:'two'};
    return {done:Promise.resolve({})};
  };
  await assert.rejects(projectAction(widget,'one',{}),/Kernel changed/);
});

test('both views can reject malformed Project records without losing the study', () => {
  const index = {path:'results/project.pscp',sha256:'hash',datasets:{
    'run_001/C':{variable:'C',shape:[6,3],saved:'2026-01-01',units:'',fingerprint:'abc'}
  }};
  const trial = {id:'a'.repeat(32),label:'Fit',saved:'2026-01-01',parameters:'',observation:'',
    path:index.path,sha256:index.sha256,spectrochempy:'1.5',inputs:{},outputs:{'run_001/C':'abc'}};
  assert.ok(validProject(index));
  assert.ok(validProject({...index,trials:[trial]}));
  for (const trials of [{},null,[null],[{id:'x'}],[{...trial,outputs:null}],[{...trial,inputs:[]}]]){
    assert.equal(validProject({...index,trials}),false);
  }
  assert.equal(validProject({...index,datasets:{'run_001/C':null}}),false);
  assert.equal(validProject(null),false);
});
