import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {ChatCheckpointRegistry} from '../chat-checkpoint.js';

// Exercise the real recovery module with only its HTTP/browser boundaries replaced.
const source = (await readFile(new URL('../restart-state.js',import.meta.url),'utf8'))
  .replace("import {ServerConnection} from '@jupyterlab/services';",'const ServerConnection = globalThis.receiptServer;')
  .replace("import {ChatCheckpointRegistry} from './chat-checkpoint';",'const ChatCheckpointRegistry = globalThis.receiptRegistry;');
test('partial restore is acknowledged durably before reload and pending transfer', async () => {
  const disk = {inputs:{A:{value:'draft A'},B:{value:'draft B'}}};
  const requests=[];
  globalThis.receiptRegistry = ChatCheckpointRegistry;
  globalThis.receiptServer = {async makeRequest(url, options){
    requests.push(options.method);
    if(options.method === 'POST') for(const id of JSON.parse(options.body).consumed) delete disk.inputs[id];
    return {ok:true,json:async()=>structuredClone(options.method === 'POST' ? {remaining:Object.keys(disk.inputs).length}:disk)};
  }};
  globalThis.window = {location:{href:'http://localhost/lab?scpy-restart=receipt'},history:{replaceState(){}}};
  const load = nonce => import('data:text/javascript;base64,'+Buffer.from(source+'\n// '+nonce).toString('base64'));
  const first = await load('first');
  let value;
  await first.restoreInput({baseUrl:'/'},'A',input=>{value=input.value;});
  assert.equal(value,'draft A');
  assert.deepEqual(Object.keys(disk.inputs),['B']);
  const reloaded = await load('reloaded');
  await reloaded.restoreInput({baseUrl:'/'},'A',()=>assert.fail('Consumed draft resurrected'));
  assert.deepEqual(await reloaded.checkpointInputs({baseUrl:'/'}),{B:{value:'draft B'}});
  assert.equal(reloaded.pendingReceipt(),'receipt');
  await reloaded.restoreInput({baseUrl:'/'},'B',()=>true);
  assert.equal(reloaded.pendingReceipt(),null);
  assert.deepEqual(disk.inputs,{});
  assert.ok(requests.filter(method=>method === 'POST').length >= 3);
});
