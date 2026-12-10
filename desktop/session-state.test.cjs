const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { EventEmitter } = require('node:events');
const { checkpointFromURL } = require('./session-state.cjs');
const { withTimeout } = require('./lifecycle.cjs');

test('only the matching loopback neutral page supplies a recovery reference', () => {
  const key = 'x'.repeat(32);
  assert.equal(checkpointFromURL(`http://127.0.0.1:8888/scpy-installer-save/restarting?checkpoint=${key}&token=private`, 8888), key);
  for (const url of [
    `http://example.org:8888/scpy-installer-save/restarting?checkpoint=${key}`,
    `http://127.0.0.1:8889/scpy-installer-save/restarting?checkpoint=${key}`,
    `http://127.0.0.1:8888/lab?checkpoint=${key}`,
    'http://127.0.0.1:8888/scpy-installer-save/restarting?checkpoint=invalid'
  ]) assert.throws(() => checkpointFromURL(url, 8888), /not confirmed/);
});

test('software manager waits for native readiness and prevents duplicate launches', async () => {
  const source = fs.readFileSync(path.join(__dirname, 'main.cjs'), 'utf8');
  const functionSource = source.slice(source.indexOf('async function manageSoftware('), source.indexOf('async function openStudy('));
  const child = new EventEmitter();
  child.stdout = new EventEmitter();
  let launches = 0;
  let refreshed = 0;
  const managers = new Map();
  const context = vm.createContext({
    rootRequired: () => '/fixture', managers,
    fs: {openSync: () => 1, closeSync() {}}, path,
    app: {getPath: () => '/profile'}, python:'/python', process:{env:{}},
    spawn: () => { launches++; return child; }, withTimeout,
    win: {isDestroyed: () => false, webContents:{send: () => {refreshed++;}}},
    dialog:{showErrorBox() {}}
  });
  vm.runInContext(functionSource, context);
  let settled = false;
  const opening = vm.runInContext('manageSoftware()', context).then(value => {settled = true; return value;});
  assert.equal(settled, false);
  assert.match(await vm.runInContext('manageSoftware()', context), /already open/);
  assert.equal(launches, 1);
  child.stdout.emit('data', '{"event":');
  assert.equal(settled, false);
  child.stdout.emit('data', '"ready"}\n');
  assert.match(await opening, /opened/);
  child.emit('exit', 0);
  assert.equal(managers.size, 0);
  assert.equal(refreshed, 1);
});


test('Home receives the safe compatibility explanation from the backend', async () => {
  const source = fs.readFileSync(path.join(__dirname, 'main.cjs'), 'utf8');
  const context = vm.createContext({python:'/python', process:{env:{}},
    execFile:(_python, _args, _options, callback)=>callback(new Error('exit1'), JSON.stringify({ok:false,error:'Save and close the ordinary browser session, then retry.'}))});
  vm.runInContext(source.slice(source.indexOf('function backend('), source.indexOf('function showHome(')), context);
  await assert.rejects(vm.runInContext('backend("open", "/fixture")', context), /Save and close the ordinary browser session/);
});
