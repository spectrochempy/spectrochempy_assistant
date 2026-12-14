const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

function fixture() {
  const elements = {};
  const node = id => elements[id] ??= {
    open:false, hidden:true, showModal(){ this.open = true; }, close(){ this.open = false; },
    focus(){}, removeAttribute(key){ delete this[key]; },
  };
  const window = {assistant:{onLabStarting(callback) { window.startLab = callback; }}};
  const timers = new Set();
  const schedule = callback => { timers.add(callback); return callback; };
  const clear = callback => timers.delete(callback);
  const document = {getElementById:node, body:{append(){}}, querySelector:()=>null};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,'progress.js'),'utf8'), {
    window, document, performance, setTimeout:schedule, setInterval:schedule,
    clearTimeout:clear, clearInterval:clear,
  });
  return {startLab:window.startLab, progress:window.operationProgress, node:name=>node('progress-'+name), timers};
}

test('fast operations leave no delayed popup or stale output', () => {
  const {progress,node,timers} = fixture();
  const check = progress.start('Check');
  progress.append('old log');
  assert.equal(node('window').open,false);
  check.finish();
  assert.equal(timers.size,0);
  progress.start('Next');
  assert.equal(node('output').textContent,'');
});

test('minimizing keeps live progress and preserves a failure across refresh', () => {
  const {progress,node,timers} = fixture();
  const install = progress.start('Install');
  for (const tick of timers) tick();
  assert.equal(node('window').open,true);
  node('toggle').onclick();
  assert.equal(node('banner').hidden,false);
  progress.append('2/5 - Installing packages');
  progress.append('Resolving dependencies');
  assert.equal(node('meter').value,1);
  assert.equal(node('meter').max,5);
  assert.match(node('banner').textContent,/Installing packages/);
  install.finish('Download failed');
  assert.equal(timers.size,0);
  assert.equal(node('window').open,true);
  assert.equal(node('banner').hidden,true);
  assert.equal(progress.start('Refresh'),undefined);
  assert.equal(node('error').textContent,'Download failed');
  node('toggle').onclick();
  const next = progress.start('Opening study');
  for (const tick of timers) tick();
  assert.equal(node('meter').value,undefined);
  assert.equal(node('error').hidden,true);
  next.finish();
  assert.equal(node('window').open,false);
  assert.equal(timers.size,0);
});

test('the first JupyterLab launch hint is scoped to the current operation', () => {
  const {progress,node,timers,startLab} = fixture();
  const first = progress.start('Opening study');
  startLab();
  for (const tick of timers) tick();
  assert.equal(node('startup').hidden,false);
  first.finish('Could not start');
  assert.equal(node('startup').hidden,true);
  node('toggle').onclick();
  const next = progress.start('Opening study');
  for (const tick of timers) tick();
  assert.equal(node('startup').hidden,true);
  next.finish();
});
