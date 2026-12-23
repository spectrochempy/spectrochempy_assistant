import test from 'node:test';
import assert from 'node:assert/strict';
import {inspectApi} from '../api-help.js';

function fixture(reply) {
  const seen = [];
  const kernel = {status: 'idle', requestExecute(request) { seen.push(request); return {done: Promise.resolve(reply)}; }};
  const widget = {isDisposed: false, sessionContext: {session: {kernel}}};
  return {widget, kernel, seen};
}

test('API lookup sends one fixed silent expression and returns its JSON', async () => {
  const data = {status: 'found', public_api_verified: false, entries: [{symbol: 'scp.PCA'}]};
  const {widget, seen} = fixture({content: {user_expressions: {api: {status: 'ok', data: {'application/json': data}}}}});
  assert.deepEqual(await inspectApi(widget, {target: 'scp.PCA'}), data);
  assert.equal(seen.length, 1);
  assert.equal(seen[0].code, '');
  assert.equal(seen[0].silent, true);
  assert.equal(seen[0].store_history, false);
  assert.equal(seen[0].allow_stdin, false);
  assert.match(seen[0].user_expressions.api, /scpy_installer_save_bridge\.api_lookup/);
});

test('API lookup rejects private or injected names before touching the kernel', async () => {
  const {widget, seen} = fixture({});
  await assert.rejects(inspectApi(widget, {target: 'scp.__class__'}), /public dotted name/);
  await assert.rejects(inspectApi(widget, {target: 'scp.fft; import os'}), /public dotted name/);
  assert.equal(seen.length, 0);
});

test('API lookup reports an unavailable kernel instead of returning guessed metadata', async () => {
  const {widget} = fixture({content: {user_expressions: {api: {status: 'error', evalue: 'NameError: jedi'}}}});
  await assert.rejects(inspectApi(widget, {target: 'scp.PCA'}), /NameError: jedi/);
  const busy = {...widget, sessionContext: {session: {kernel: {status: 'busy'}}}};
  await assert.rejects(inspectApi(busy, {target: 'scp.PCA'}), /idle notebook kernel/);
});
