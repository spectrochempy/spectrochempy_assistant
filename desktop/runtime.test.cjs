const assert = require('node:assert/strict');
const test = require('node:test');
const path = require('node:path');
const {runtime} = require('./runtime.cjs');

test('installed app uses only its bundled controller and upstream', () => {
  const result = runtime({isPackaged:true}, '/app/resources', '/app/resources/app', {
    SCPY_DESKTOP_PYTHON:'/unrelated/python', SCPY_JLD_SOURCE:'/unrelated/upstream',
  });
  assert.equal(result.upstream, path.join('/app/resources/app','upstream'));
  assert.equal(result.executable, path.join('/app/resources','controller','SCPY-Desktop-Controller'+(process.platform==='win32'?'.exe':'')));
  assert.deepEqual(result.prefix, []);
});

test('source launcher retains the Python module boundary', () => {
  assert.throws(()=>runtime({isPackaged:false},'', '', {}), /scripts\/desktop.py/);
  const result = runtime({isPackaged:false},'', '', {SCPY_DESKTOP_PYTHON:'/python',SCPY_JLD_SOURCE:'/upstream'});
  assert.equal(result.executable,'/python');
  assert.deepEqual(result.prefix,['-m','scpy_installer.desktop_backend']);
});
