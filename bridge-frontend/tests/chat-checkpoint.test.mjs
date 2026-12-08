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
