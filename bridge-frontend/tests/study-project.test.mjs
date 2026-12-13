import {test} from 'node:test';
import assert from 'node:assert/strict';
import {projectAction} from '../study-project.js';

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
