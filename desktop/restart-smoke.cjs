const path = require('node:path');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const upstream = process.env.SCPY_JLD_SOURCE;
const { _electron } = require(path.join(upstream, 'node_modules', 'playwright'));
const workspace = process.env.SCPY_DESKTOP_WORKSPACE;
const output = process.env.SCPY_DESKTOP_SMOKE_OUTPUT;
if (!workspace || !output || !process.env.SCPY_DESKTOP_PROFILE) throw new Error('Choose a disposable workspace, profile and output directory.');
const marker = 'Unsaved notebook edit ' + Date.now();
let application;

async function poll(operation, label, timeout = 150000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    const result = await operation();
    if (result) return result;
    await new Promise(resolve => setTimeout(resolve, 200));
  }
  throw new Error('Application restart trial timed out: ' + label);
}

async function launch() {
  application = await _electron.launch({ executablePath: require(path.join(upstream, 'node_modules/electron')), args: ['--no-sandbox', __dirname], env: { ...process.env }, timeout: 30000 });
  const page = await application.firstWindow();
  await page.getByRole('button', { name: 'Desktop trial', exact: false }).waitFor({ timeout: 60000 });
  await page.waitForFunction(() => !document.getElementById('create').disabled, null, {timeout:60000});
  return page;
}

async function labInspect(source) {
  return application.evaluate(({ webContents }, code) => {
    const contents = webContents.getAllWebContents().find(item => {
      try { return new URL(item.getURL()).hostname === '127.0.0.1'; } catch { return false; }
    });
    if (!contents) return null;
    return contents.executeJavaScript(`Promise.resolve().then(() => (${code})).catch(error => ({__error:error.message}))`).catch(() => null);
  }, source);
}

const notebook = "[...(window.jupyterapp || window.jupyterlab).shell.widgets('main')].find(widget => widget.context?.path === 'studies/desktop-trial/desktop-trial.ipynb')";

async function openCard(page) {
  assert.equal(await page.evaluate(() => window.assistant.openStudy('desktop-trial')), '');
  await poll(() => labInspect(`Boolean((${notebook})?.content?.model?.cells)`), 'notebook open');
}

async function waitForKernels() {
  // Fixture notebooks are never executed; wait for their newly started kernels
  // before requesting a checkpoint, which correctly rejects startup activity.
  await poll(() => labInspect("[...(window.jupyterapp||window.jupyterlab).shell.widgets('main')].every(widget => !widget.sessionContext || widget.sessionContext.session?.kernel?.status === 'idle')"), 'renderer kernel ready');
  await poll(() => labInspect("fetch('/api/kernels').then(response => response.ok ? response.json() : null).then(kernels => Array.isArray(kernels) && kernels.every(kernel => kernel.execution_state === 'idle' && kernel.last_activity))"), 'server kernels ready');
}

async function quit() {
  await waitForKernels();
  await application.evaluate(({ dialog }) => { dialog.showMessageBox = async () => ({ response: 0 }); dialog.showErrorBox = (_title, message) => {global.scpySmokeError = message;}; });
  const process = application.process();
  const exited = new Promise(resolve => process.once('exit', resolve));
  await application.evaluate(({ BrowserWindow }) => { BrowserWindow.getAllWindows()[0].close(); });
  let timer;
  try {
    await Promise.race([exited, new Promise((_resolve, reject) => {
      timer = setTimeout(async () => {
        const error = await application.evaluate(() => global.scpySmokeError).catch(() => null);
        reject(new Error(error || 'Desktop did not finish its guarded quit.'));
      }, 90000);
    })]);
  }
  finally {clearTimeout(timer);}
}

(async () => {
  fs.mkdirSync(output, {recursive:true});
  const folder = path.join(workspace, 'workspace/studies/desktop-trial');
  const history = path.join(folder, 'desktop-trial.chat');
  const configuration = path.join(workspace, 'config/assistant-ai.json');
  for (const [file, value] of [[history,{messages:[{id:'historic',body:'Saved conversation'}]}],
    [configuration,{persona_id:'historic',name:'Archived configuration'}]]) {
    if (!fs.existsSync(file)) fs.writeFileSync(file, JSON.stringify(value), {flag:'wx'});
  }
  const archived = [history, configuration].map(file=>[file,fs.readFileSync(file)]);
  let page = await launch();
  await openCard(page);
  await labInspect(`(${notebook}).content.model.cells.get(0).sharedModel.setSource(${JSON.stringify(marker)})`);
  assert.equal(await labInspect(`(${notebook}).context.model.dirty`),true);
  assert.equal(await labInspect("(window.jupyterapp || window.jupyterlab).commands.hasCommand('scpy-assistant:setup-chat')"),false);
  await quit();

  page = await launch();
  assert.equal(await page.evaluate(() => window.assistant.resumeStudy()), '');
  await poll(() => labInspect(`(${notebook})?.content?.model?.cells.get(0)?.sharedModel.getSource()===${JSON.stringify(marker)}`), 'saved notebook visible after restart');
  await waitForKernels();
  const {execFile} = require('node:child_process');
  await new Promise((resolve,reject)=>execFile(process.env.SCPY_DESKTOP_PYTHON,
    ['-c',"import sys; from pathlib import Path; from scpy_installer.restart import apply_change,running_servers,_bridge_request; root=Path(sys.argv[1]); servers=running_servers(root); assert len(servers)==1; assert _bridge_request(servers[0],'capabilities')['desktop']; apply_change(root,lambda:None,servers,save_mode='save',no_browser=True,emit=lambda text:None)",workspace],
    {env:process.env,timeout:180000},error=>error?reject(error):resolve()));
  await poll(() => labInspect(`(${notebook})?.content?.model?.cells.get(0)?.sharedModel.getSource()===${JSON.stringify(marker)}`), 'saved notebook visible after restart');
  for (const [file, original] of archived) assert.deepEqual(fs.readFileSync(file), original);
  await quit();
  fs.writeFileSync(path.join(output, 'restart-result.json'), JSON.stringify({
    platform:process.platform, notebookDraftSaved:true, archivedFilesUnchanged:true, maintenanceReconnect:true,
  }, null, 2));
})().catch(async error => { console.error(error.message); process.exitCode = 1;
  if (application && application.process().exitCode === null) {
    const diagnostic = await labInspect("(() => {const lab=window.jupyterapp||window.jupyterlab; return {path:location.pathname,status:document.getElementById('status')?.textContent,collapsed:lab?.shell.rightCollapsed,widgets:lab?[...lab.shell.widgets('right')].map(w=>({id:w.id,path:w.context?.path,visible:w.isVisible,inputLength:w.content?.model?.input?.value?.length})):[]};})()");
    fs.writeFileSync(path.join(output,'failure.json'), JSON.stringify(diagnostic,null,2));
  }
}).finally(async () => {
  if (application && application.process().exitCode === null) {
    try { require('node:child_process').execFileSync(process.env.SCPY_DESKTOP_PYTHON, ['-m', 'scpy_installer.desktop_backend', 'stop', workspace, '--mode', 'save'], {env:process.env,timeout:90000,stdio:'ignore'}); } catch {}
    await application.evaluate(({ app }) => app.exit()).catch(() => {});
  }
});
