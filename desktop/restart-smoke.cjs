const path = require('node:path');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const upstream = process.env.SCPY_JLD_SOURCE;
const { _electron } = require(path.join(upstream, 'node_modules', 'playwright'));
const workspace = process.env.SCPY_DESKTOP_WORKSPACE;
const output = process.env.SCPY_DESKTOP_SMOKE_OUTPUT;
if (!workspace || !output || !process.env.SCPY_DESKTOP_PROFILE) throw new Error('Choose a disposable workspace, profile and output directory.');
const marker = 'Unsent Desktop draft ' + Date.now();
const markerB = marker + ' B';
let application;

async function poll(operation, timeout = 150000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    const result = await operation();
    if (result) return result;
    await new Promise(resolve => setTimeout(resolve, 200));
  }
  throw new Error('Application restart trial timed out.');
}

async function launch() {
  application = await _electron.launch({ executablePath: path.join(upstream, 'node_modules/electron/dist/electron'), args: ['--no-sandbox', __dirname], env: { ...process.env }, timeout: 30000 });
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

const chat = "[...(window.jupyterapp || window.jupyterlab).shell.widgets('right')].find(widget => widget.hasClass('scpy-study-chat'))";
const chatA = "[...(window.jupyterapp || window.jupyterlab).shell.widgets('right')].find(widget => widget.context?.path === 'studies/desktop-trial/desktop-trial.chat')";
const chatB = "[...(window.jupyterapp || window.jupyterlab).shell.widgets('right')].find(widget => widget.context?.path === 'studies/desktop-second/desktop-second.chat')";

async function openCard(page, title) {
  await application.evaluate(({ Menu }) => Menu.getApplicationMenu().items[0].submenu.items[0].click());
  await poll(() => page.locator('#create').isEnabled());
  await page.evaluate(value => [...document.querySelectorAll('button.study')].find(button => button.textContent.includes(value)).click(), title);
  await poll(() => page.locator('#create').isEnabled());
}

async function openChat(expression) {
  await poll(() => labInspect("Boolean([...document.querySelectorAll('#scpy-assistant-panel button')].find(button => button.textContent === 'Open study chat' && !button.disabled))"));
  await labInspect("[...document.querySelectorAll('#scpy-assistant-panel button')].find(button => button.textContent === 'Open study chat').click()");
  await poll(() => labInspect(`Boolean((${expression})?.content?.model?.input)`));
}

async function restoredChat(expression, value) {
  return poll(async () => {
    const result = await labInspect(`(() => {const widget=(${expression}); const model=widget?.content?.model; return model ? {id:model.id,value:model.input.value,visible:widget.isVisible} : null;})()`);
    return result?.value === value && result.visible ? result : null;
  }, 60000);
}

async function waitForKernels() {
  // Fixture notebooks are never executed; wait for their newly started kernels
  // before requesting a checkpoint, which correctly rejects startup activity.
  await poll(() => labInspect("[...(window.jupyterapp||window.jupyterlab).shell.widgets('main')].every(widget => !widget.sessionContext || widget.sessionContext.session?.kernel?.status === 'idle')"));
  await poll(() => labInspect("fetch('/api/kernels').then(response => response.ok ? response.json() : null).then(kernels => Array.isArray(kernels) && kernels.every(kernel => kernel.execution_state === 'idle' && kernel.last_activity))"));
}

async function quit() {
  await waitForKernels();
  await application.evaluate(({ dialog }) => { dialog.showMessageBox = async () => ({ response: 0 }); dialog.showErrorBox = (_title, message) => {global.scpySmokeError = message;}; });
  const process = application.process();
  const exited = new Promise(resolve => process.once('exit', resolve));
  await application.evaluate(({ BrowserWindow }) => { BrowserWindow.getAllWindows()[0].close(); });
  let timer;
  try { await Promise.race([exited, new Promise((_resolve, reject) => {timer = setTimeout(() => reject(new Error('Desktop did not finish its guarded quit.')), 90000);})]); }
  finally {clearTimeout(timer);}
}

(async () => {
  fs.mkdirSync(output, { recursive: true });
  const history = JSON.parse(fs.readFileSync(path.join(workspace, 'workspace/studies/desktop-trial/desktop-trial.chat'), 'utf8')).messages.map(({id,body})=>({id,body}));
  let page = await launch();
  await page.evaluate(() => [...document.querySelectorAll('button.study')].find(button => button.textContent.includes('Desktop trial')).click());
  await poll(() => page.locator('#create').isEnabled());
  assert.equal(await page.locator('#status').textContent(), '');
  await poll(() => labInspect("Boolean(document.querySelector('#scpy-assistant-panel button') && [...document.querySelectorAll('#scpy-assistant-panel button')].find(button => button.textContent === 'Open study chat' && !button.disabled))"));
  await labInspect("[...document.querySelectorAll('#scpy-assistant-panel button')].find(button => button.textContent === 'Open study chat').click()");
  await poll(() => labInspect(`Boolean((${chat})?.content?.model?.input)`));
  const info = await labInspect(`(() => {const widget=${chat}; const model=widget.content.model; return {keys:Object.keys(model),methods:Object.getOwnPropertyNames(Object.getPrototypeOf(model)),contentKeys:Object.keys(widget.content)};})()`);
  fs.writeFileSync(path.join(output, 'chat-model-api.json'), JSON.stringify(info, null, 2));
  const id = await labInspect(`(async () => {const model=(${chat}).content.model; await model.ready; model.input.value=${JSON.stringify(marker)}; return model.id;})()`);
  console.log('Native chat opened and unsent draft entered without submitting.');
  await openCard(page, 'Desktop second');
  await openChat(chatB);
  const idB = await labInspect(`(async () => {const model=(${chatB}).content.model; await model.ready; model.input.value=${JSON.stringify(markerB)}; return model.id;})()`);
  console.log('Second study has a distinct draft; first study chat is retained off the shell.');
  await quit();
  console.log('First application process exited after guarded save and stop.');
  page = await launch();
  await page.getByRole('button', { name: 'Resume study', exact: true }).waitFor();
  await page.evaluate(() => document.getElementById('resume').click());
  await poll(() => page.locator('#create').isEnabled());
  const diagnostic = await labInspect(`(() => {const lab=window.jupyterapp||window.jupyterlab; return {hasReceipt:new URL(location.href).searchParams.has('scpy-restart'),widgets:['main','right'].flatMap(area=>[...lab.shell.widgets(area)].map(widget=>({area,id:widget.id,path:widget.context?.path,classes:widget.node.className,inputLength:widget.content?.model?.input?.value?.length}))),dialogs:[...document.querySelectorAll('.jp-Dialog-body')].map(node=>node.textContent)};})()`);
  fs.writeFileSync(path.join(output, 'after-restart.json'), JSON.stringify(diagnostic, null, 2));
  assert.equal((await restoredChat(chatB, markerB)).id, idB);
  console.log('Second application process restored the second study draft and identity.');
  await waitForKernels();
  console.log('Restored fixture kernels are idle before maintenance.');
  const { execFile } = require('node:child_process');
  await new Promise((resolve, reject) => execFile(process.env.SCPY_DESKTOP_PYTHON, ['-c', "import sys; from pathlib import Path; from scpy_installer.restart import apply_change,running_servers,_bridge_request; root=Path(sys.argv[1]); servers=running_servers(root); assert len(servers)==1; assert _bridge_request(servers[0],'capabilities')['desktop']; apply_change(root,lambda:None,servers,save_mode='save',no_browser=True,emit=lambda text:None)", workspace], {env:process.env,timeout:180000}, error => error ? reject(new Error('Managed maintenance cycle failed.')) : resolve()));
  console.log('Maintenance backend returned; waiting for embedded reconnection.');
  assert.equal((await restoredChat(chatB, markerB)).id, idB);
  console.log('Guarded maintenance cycle preserved Desktop mode and the visible draft. No package replacement requested.');
  await quit();
  page = await launch();
  await page.evaluate(() => document.getElementById('resume').click());
  await poll(() => page.locator('#create').isEnabled());
  assert.equal((await restoredChat(chatB, markerB)).id, idB);
  await openCard(page, 'Desktop trial');
  await openChat(chatA);
  assert.equal((await restoredChat(chatA, marker)).id, id);
  const restoredHistory = await labInspect(`(${chatA}).content.model.toJSON().messages.map(({id,body})=>({id,body}))`);
  assert.deepEqual(restoredHistory, history);
  console.log('Third application process recovered the unopened first-study draft and unchanged history.');
  await quit();
  page = await launch();
  await page.evaluate(() => document.getElementById('resume').click());
  await poll(() => page.locator('#create').isEnabled());
  await restoredChat(chatA, marker);
  await labInspect("(window.jupyterapp||window.jupyterlab).shell.collapseRight()");
  await quit();
  page = await launch();
  await page.evaluate(() => document.getElementById('resume').click());
  await poll(() => page.locator('#create').isEnabled());
  assert.equal(await labInspect("(window.jupyterapp||window.jupyterlab).shell.rightCollapsed"), true);
  console.log('Collapsed right sidebar stayed collapsed after relaunch.');
  await labInspect("(window.jupyterapp||window.jupyterlab).shell.activateById('jp-property-inspector')");
  await poll(() => labInspect("[...(window.jupyterapp||window.jupyterlab).shell.widgets('right')].find(widget=>widget.id==='jp-property-inspector')?.isVisible"));
  await quit();
  page = await launch();
  await page.evaluate(() => document.getElementById('resume').click());
  await poll(() => page.locator('#create').isEnabled());
  assert.equal(await labInspect("[...(window.jupyterapp||window.jupyterlab).shell.widgets('right')].find(widget=>widget.id==='jp-property-inspector')?.isVisible"), true);
  console.log('Property Inspector stayed selected instead of forcing the chat open.');
  await openChat(chatA);
  await restoredChat(chatA, marker);
  await quit();
  fs.writeFileSync(path.join(output, 'restart-result.json'), JSON.stringify({ platform:process.platform, fullApplicationRestarts:5, sidebarModes:['chat','collapsed','inspector'], sameChatIdentities:true, exactDrafts:2, historyUnchanged:true, maintenanceReconnect:true, submittedMessages:0 }, null, 2));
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
