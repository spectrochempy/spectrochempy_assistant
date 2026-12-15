import test from 'node:test';
import assert from 'node:assert/strict';
import {setTimeout as wait} from 'node:timers/promises';
import {observeRuns} from '../native-runs.js';

function setup() {
  const signal=()=>{
    const listeners=new Set();
    return {connect:f=>listeners.add(f),disconnect:f=>listeners.delete(f),
      emit:(...args)=>listeners.forEach(f=>f(...args))};
  };
  const kernel={anyMessage:signal()};
  const sessionContext={kernelChanged:signal(),session:{kernel}};
  const widgets=['a','b'].map(id=>({
    model:{type:'code',id,sharedModel:{getSource:()=>id},outputs:[]},outputArea:{}
  }));
  const runs=[],layouts=[];
  let enabled=true;
  const stop=observeRuns({sessionContext,content:{widgets,model:{cells:{length:widgets.length,get:i=>widgets[i].model}}}},()=>enabled,
    (cells,layout)=>{runs.push(cells);layouts.push(layout);},assert.fail);
  function execute(i,count,{status='ok',...overrides}={}) {
    const {model,outputArea}=widgets[i];
    const msg={header:{msg_type:'execute_request',msg_id:String(count)},
      content:{code:model.id,...overrides},metadata:{cellId:model.id}};
    kernel.anyMessage.emit(kernel,{direction:'send',msg});
    const done=Promise.resolve({content:{status,execution_count:count}});
    outputArea.future={msg,done};
    done.then(()=>{model.executionCount=count;});
  }
  return {runs,layouts,widgets,execute,stop,pause:()=>{enabled=false;}};
}

test('group requests issued together and keep subsequent individual runs separate',async()=>{
  const {runs,execute}=setup();
  execute(0,1);
  execute(1,2);
  await wait(20);
  execute(0,3);
  await wait(20);
  assert.deepEqual(runs.map(group=>group.map(cell=>cell.count)),[[1,2],[3]]);
});

test('skip probes, failed groups, unrelated code, managed executions and detached notebooks',async()=>{
  const {runs,execute,pause,stop}=setup();
  execute(0,1);
  execute(1,2,{status:'error'});
  await wait(20);
  execute(0,3,{silent:true});
  execute(1,4,{store_history:false});
  execute(0,5,{code:'other'});
  pause();
  execute(1,6);
  stop();
  await wait(20);
  assert.deepEqual(runs,[]);
});

test('partial native run retains unexecuted sources as they were at dispatch',async()=>{
  const {runs,layouts,widgets,execute}=setup();
  execute(1,1);
  widgets[0].model.sharedModel.getSource=()=> 'later edit';
  await wait(25);
  assert.deepEqual(runs[0].map(c=>c.id),['b']);
  assert.deepEqual(layouts[0].map(c=>c.source),['a','b']);
});
