import test from 'node:test';
import assert from 'node:assert/strict';
import {observeRestore} from '../restore-session.js';

function signal() {
  const handlers=new Set();
  return {connect:fn=>handlers.add(fn),disconnect:fn=>handlers.delete(fn),
    emit:value=>handlers.forEach(fn=>fn(null,value))};
}
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const reply=(history=[])=>({content:{history},header:{session:'new'}});
function fixture(history) {
  const kernel={connectionStatus:'connected',info:{language_info:{name:'python'}},
    statusChanged:signal(),connectionStatusChanged:signal(),iopubMessage:signal(),
    requestHistory:history};
  const context={kernelChanged:signal(),session:{kernel}};
  let prompt=null;
  const stop=observeRestore(context,value=>{prompt=value;});
  return {kernel,context,stop,prompt:()=>prompt};
}

test('offer uses the current session only and disappears on execution',async()=>{
  let request;
  const f=fixture(options=>{request=options;return reply();});
  await tick();
  assert.deepEqual(request,{hist_access_type:'range',session:0,start:1,stop:2,raw:false,output:false});
  assert.equal(typeof f.prompt(),'function');
  f.kernel.iopubMessage.emit({header:{msg_type:'execute_input'}});
  assert.equal(f.prompt(),null);
  f.stop();
});

test('a late empty history cannot revive a prompt after execution or detachment',async()=>{
  for (const action of ['execute','detach']) {
    let finish;
    const f=fixture(()=>new Promise(resolve=>{finish=resolve;}));
    await tick();
    if (action==='execute') f.kernel.iopubMessage.emit({header:{msg_type:'execute_input'}});
    else f.stop();
    finish(reply());
    await tick();
    assert.equal(f.prompt(),null);
    f.stop();
  }
});

test('existing input or unavailable history leaves the notebook alone',async()=>{
  for (const history of [()=>reply([[1,1,'x']]),()=>{throw Error('offline');}]) {
    const f=fixture(history);
    await tick();
    assert.equal(f.prompt(),null);
    f.stop();
  }
});
