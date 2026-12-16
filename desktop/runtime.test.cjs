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

test('Dev kernel reports the checkout state only for its configured workspace', async t => {
  const fs = require('node:fs/promises');
  const {execFileSync} = require('node:child_process');
  const {devSources} = require('./runtime.cjs');
  const root = await fs.mkdtemp(path.join(require('node:os').tmpdir(), 'local sources '));
  t.after(() => fs.rm(root, {recursive:true, force:true}));
  const git = (...args) => execFileSync('git', args, {cwd:root, encoding:'utf8'}).trim();
  const src = path.join(root, 'src');
  const file = path.join(src, 'spectrochempy', '__init__.py');
  const spec = path.join(root, 'kernel.json');
  const env = {SCPY_DEV_KERNEL_SPEC:spec, SCPY_DESKTOP_WORKSPACE:root};
  await fs.mkdir(path.dirname(file), {recursive:true});
  await fs.writeFile(file, '');
  await fs.writeFile(spec, JSON.stringify({env:{PYTHONPATH:src}}));
  assert.deepEqual(await devSources({isPackaged:true},root,env), []);
  assert.deepEqual(await devSources({},root+'-other',env), []);
  assert.deepEqual(await devSources({},root,{}), []);
  assert.deepEqual(await devSources({},root,env), [{name:'Core',src}]);
  git('init','-q','-b','dev/assistant');
  git('add','.');
  git('-c','user.name=Test','-c','user.email=test@example.invalid','-c','commit.gpgSign=false','commit','-qm','Initial');
  const commit = git('rev-parse','HEAD').slice(0,9);
  assert.deepEqual(await devSources({},root,env), [{name:'Core',src,branch:'dev/assistant',commit,modified:false}]);
  await fs.appendFile(file,'# modified');
  assert.equal((await devSources({},root,env))[0].modified,true);
  await fs.writeFile(spec, JSON.stringify({env:{PYTHONPATH:[src,path.join(root,'nmr','src')].join(path.delimiter)}}));
  assert.equal((await devSources({},root,env))[1].missing,true);
});
