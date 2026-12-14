// Test a real packaged/installed binary. No external workspace or scientific execution.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const { _electron } = require(path.join(process.env.SCPY_JLD_SOURCE, 'node_modules/playwright'));
const binary = process.env.SCPY_PACKAGED_BINARY;
const output = process.env.SCPY_DESKTOP_SMOKE_OUTPUT;
if (!binary || !output) throw Error('Set an explicit packaged binary and disposable output folder.');
fs.mkdirSync(output, {recursive:true});
const profile = path.join(output,'profile');
if (fs.existsSync(profile)) throw Error('Choose a fresh output folder/profile.');
let application;
(async()=>{
  const fixture = path.join(output,'fixture');
  fs.mkdirSync(path.join(fixture,'workspace'),{recursive:true});
  // An ordinary test venv inherits build-machine package metadata for inventory
  // only. No scientific imports, Jupyter server or model provider are invoked.
  if (!process.env.SCPY_PACKAGED_FIXTURE_PYTHON) throw Error('Set the build Python for the disposable inventory fixture.');
  execFileSync(process.env.SCPY_PACKAGED_FIXTURE_PYTHON,['-m','venv','--system-site-packages',path.join(fixture,'env')]);
  fs.writeFileSync(path.join(fixture,'.spectrochempy-workspace.json'),JSON.stringify({
    kind:'spectrochempy-workspace-prototype-v1',id:'a'.repeat(32),root:fixture,status:'ready',
  }));
  fs.mkdirSync(profile);
  fs.writeFileSync(path.join(profile,'workspace.json'),JSON.stringify({root:fixture}));
  const env = {...process.env, SCPY_DESKTOP_PROFILE:profile};
  for (const key of ['SCPY_JLD_SOURCE','SCPY_DESKTOP_PYTHON','SCPY_DESKTOP_WORKSPACE','PYTHONPATH','PYTHONHOME','VIRTUAL_ENV','CONDA_PREFIX']) delete env[key];
  const args = process.env.SCPY_PACKAGED_TEST_NO_SANDBOX==='1' ? ['--no-sandbox'] : [];
  application = await _electron.launch({executablePath:binary,chromiumSandbox:!args.length,args,env,timeout:60000});
  const page = await application.firstWindow();
  await page.waitForFunction(()=>window.assistant && !document.getElementById('choose').disabled);
  const version = require('./package.json').version;
  await page.getByRole('heading',{name:`SpectroChemPy Assistant v${version}`,exact:true}).waitFor();
  assert.equal(await page.locator('#status').textContent(),'');
  assert.equal(await page.locator('header img').evaluate(img=>img.complete && img.naturalWidth>0),true);
  const details = await application.evaluate(({app, Menu})=>({
    arch: process.arch,
    appImage: process.platform === 'linux' && Boolean(process.env.APPIMAGE),
    noSandbox: app.commandLine.hasSwitch('no-sandbox'),
    packaged:app.isPackaged, resources:process.resourcesPath, app:app.getAppPath(),
    menuName: Menu.getApplicationMenu().items[0].label,
  }));
  assert.equal(details.packaged,true);
  await page.getByRole('button',{name:'About & licenses',exact:true}).waitFor();
  const credits = path.join(details.app,'licenses');
  for (const file of ['LICENSE','THIRD_PARTY_NOTICES.md','JupyterLab-Desktop.txt','Electron.txt',
    'LICENSES.chromium.html','Python.txt','third-party-licenses.json']) {
    assert.ok(fs.statSync(path.join(credits,file)).size > 0, file);
  }
  for (const name of ['uv','pyinstaller','packaging','certifi','mcp']) {
    assert.ok(fs.readdirSync(credits).some(entry => entry.startsWith(name+'-')), name);
  }
  assert.equal(details.arch,process.arch);
  const linuxPackage = process.platform === 'linux'
    ? JSON.parse(fs.readFileSync(path.join(details.app,'package.json'),'utf8')).linuxPackage : undefined;
  if (process.platform === 'linux') assert.equal(details.appImage,linuxPackage === 'AppImage');
  if (process.env.SCPY_LINUX_PACKAGE) assert.equal(linuxPackage,process.env.SCPY_LINUX_PACKAGE);
  assert.equal(details.appImage,binary.endsWith('.AppImage'));
  if (details.appImage) {
    await page.waitForFunction(() => document.getElementById('copy-external-mcp').hidden);
    await assert.rejects(page.evaluate(() => window.assistant.copyAgentConfig('codex')), /temporary paths/);
    assert.equal(await page.evaluate(() => window.assistant.agentStatus()),false);
  }
  if (!args.length) assert.equal(details.noSandbox,false);
  if (process.platform === 'darwin') assert.equal(details.menuName, 'SpectroChemPy Assistant');
  const controller = path.join(details.resources,'controller','SCPY-Desktop-Controller'+(process.platform==='win32'?'.exe':''));
  const self = JSON.parse(execFileSync(controller,['--self-check'],{env,encoding:'utf8'}));
  assert.equal(self.ok,true); assert.equal(self.frozen,true);
  const run = (...args) => JSON.parse(execFileSync(controller,args,{env,encoding:'utf8'}));
  assert.deepEqual(run('session-state',fixture),{ok:true,result:{running:false}});
  await page.selectOption('#theme', 'dark');
  await page.waitForFunction(() => document.documentElement.dataset.theme === 'dark');
  await page.click('#open-demo');
  await page.locator('#demo-dialog[open]').waitFor();
  assert.equal(run('status', fixture).result.studies.length, 0);
  await page.click('#close-demo');
  await page.locator('#start-study').click();
  await page.locator('#title').fill('Packaged trial');
  await page.locator('#create').click();
  await page.getByRole('button',{name:/Packaged trial/}).waitFor();
  // This inventory-only fixture has no running scientific environment.
  await page.waitForFunction(() => document.getElementById('status').textContent.includes('Study created, but JupyterLab could not open it'));
  assert.deepEqual(run('session-state',fixture),{ok:true,result:{running:false}});
  const status = run('status',fixture);
  assert.equal(status.ok,true);
  assert.equal(status.result.studies[0].title,'Packaged trial');
  await page.screenshot({path:path.join(output,'home.png')});
  await application.close(); application=null;
  fs.writeFileSync(path.join(output,'result.json'),JSON.stringify({
    platform:process.platform,arch:details.arch,linuxPackage,packaged:true,controllerFrozen:true,logoLoaded:true,
    sourceEnvironmentRemoved:true,sandboxDisabledForTest:args.length>0,
    fixtureStudyCreated:true,notebookExecutions:0,modelMessages:0,
  },null,2));
  console.log('Packaged application Home, frozen controller and disposable study passed.');
})().catch(error=>{console.error(error);process.exitCode=1;}).finally(async()=>{
  if(application) await application.close().catch(()=>{});
});
