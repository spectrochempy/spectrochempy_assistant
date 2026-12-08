import {test} from 'node:test';
import assert from 'node:assert/strict';
import {snapshotChatInput} from '../chat-checkpoint.js';

test('thinking or tool processing blocks each restart checkpoint without a writer', () => {
  const input = {value:'unsent', attachments:[], mentions:[]};
  const chat = {input, writers:[]};
  const session = {processing:true};
  assert.throws(() => snapshotChatInput(input,chat,session,{}), /still running/);
  session.processing = false;
  assert.equal(snapshotChatInput(input,chat,session,{}).value,'unsent');
  session.processing = true;
  assert.throws(() => snapshotChatInput(input,chat,session,{}), /still running/);
});

test('native bot writer and an unfinished message edit are refused', () => {
  const input = {value:'unsent', attachments:[], mentions:[]};
  assert.throws(() => snapshotChatInput(input,{input,writers:[{user:{bot:true}}]},null,{}), /still running/);
  assert.throws(() => snapshotChatInput(input,{input:{},writers:[]},null,{}), /editing/);
});

import {ChatCheckpointRegistry} from '../chat-checkpoint.js';
class Signal {
  slots=new Set();
  connect(slot){this.slots.add(slot);}
  disconnect(slot){this.slots.delete(slot);}
  emit(){for(const slot of [...this.slots])slot();}
}
function loaded(id){
  const input={value:'draft '+id,attachments:[{type:'file',value:id+'.txt'}],mentions:[],onDisposed:new Signal()};
  return {input,writers:[],disposed:new Signal()};
}

test('native A to B toolbar disposal retains model-owned drafts and active processing checks',()=>{
  const registry=new ChatCheckpointRegistry();
  const a=loaded('A'),b=loaded('B');
  const stateA={processing:false},stateB={processing:false};
  registry.register('A',a.input,a,()=>stateA,()=>({selectedId:'connector-a'}));
  // MultiChatPanel retains A's model while disposing its toolbar and showing B.
  registry.register('B',b.input,b,()=>stateB,()=>({selectedId:'connector-b'}));
  registry.register('A',a.input,a,()=>stateA,()=>({selectedId:'connector-a'}));
  assert.equal(registry.models.size,2);
  assert.deepEqual(registry.snapshot().A.attachments,[{type:'file',value:'A.txt'}]);
  assert.equal(registry.snapshot().B.value,'draft B');
  stateA.processing=true;
  assert.throws(()=>registry.snapshot(),/still running/);
  stateA.processing=false;
  a.disposed.emit();
  assert.deepEqual(Object.keys(registry.snapshot()),['B']);
});

test('unopened recovery drafts survive another restart and live inputs override old receipts',()=>{
  const registry=new ChatCheckpointRegistry(), b=loaded('B');
  registry.register('B',b.input,b,()=>({processing:false}),()=>({}));
  const pending={A:{value:'not yet reopened',attachments:[{type:'file',value:'raw.txt'}]},B:{value:'old'}};
  assert.equal(registry.snapshot(pending).A.value,'not yet reopened');
  assert.equal(registry.snapshot(pending).B.value,'draft B');
});
