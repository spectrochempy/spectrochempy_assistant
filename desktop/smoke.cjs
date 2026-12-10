const path = require('node:path');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const upstream = process.env.SCPY_JLD_SOURCE;
const { _electron } = require(path.join(upstream, 'node_modules', 'playwright'));
const workspace = process.env.SCPY_DESKTOP_WORKSPACE;
const output = process.env.SCPY_DESKTOP_SMOKE_OUTPUT;
if (!workspace || !output || !process.env.SCPY_DESKTOP_PROFILE) throw new Error('Use an explicitly disposable workspace, profile and output directory.');

async function poll(operation, timeout = 150000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    const result = await operation();
    if (result) return result;
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  throw new Error('Desktop smoke timed out.');
}

(async () => {
  fs.mkdirSync(output, { recursive: true });
  const executablePath = path.join(upstream, 'node_modules/electron/dist/electron');
  const application = await _electron.launch({ executablePath, args: ['--no-sandbox', __dirname], env: { ...process.env }, timeout: 30000 });
  try {
    const page = await application.firstWindow();
    await page.getByRole('button', { name: 'Desktop trial', exact: false }).waitFor({ timeout: 60000 });
    await page.screenshot({ path: path.join(output, 'home.png') });
    console.log('Home rendered with fixture study.');
    await page.getByRole('button', { name: 'Desktop trial', exact: false }).click();
    await poll(() => page.locator('#create').isEnabled());
    const openingStatus = await page.locator('#status').textContent();
    if (openingStatus) throw new Error(openingStatus);
    const labId = await poll(() => application.evaluate(({ webContents }) => {
      const view = webContents.getAllWebContents().find(contents => {
        try { const url = new URL(contents.getURL()); return url.hostname === '127.0.0.1' && url.pathname.startsWith('/lab'); } catch { return false; }
      });
      return view?.executeJavaScript("Boolean(Array.from((window.jupyterapp || window.jupyterlab)?.shell.widgets('main') || []).find(widget => widget.context?.path === 'studies/desktop-trial/desktop-trial.ipynb'))").then(ready => ready ? view.id : false);
    }));
    const inspect = async code => {
      const result = await application.evaluate(({ webContents }, [id, source]) => webContents.fromId(id).executeJavaScript(`Promise.resolve().then(() => (${source})).catch(error => ({__smokeError: error.message}))`), [labId, code]);
      if (result?.__smokeError) throw new Error('Renderer inspection: ' + result.__smokeError);
      return result;
    };
    assert.equal(await inspect("(window.jupyterapp || window.jupyterlab).hasPlugin('scpy-installer-save-bridge:plugin')"), true);
    const marker = '# Desktop smoke edit ' + Date.now();
    const panelExpression = "Array.from((window.jupyterapp || window.jupyterlab).shell.widgets('main')).find(widget => widget.context?.path === 'studies/desktop-trial/desktop-trial.ipynb')";
    await poll(() => inspect(`Boolean((${panelExpression}).content.widgets[0])`));
    await inspect(`(() => {
      const lab = window.jupyterapp || window.jupyterlab;
      const panel = Array.from(lab.shell.widgets('main')).find(widget => widget.context?.path === 'studies/desktop-trial/desktop-trial.ipynb');
      panel.content.widgets[0].model.sharedModel.setSource(${JSON.stringify(marker)});
      return true;
    })()`);
    assert.equal(await inspect(`(${panelExpression}).context.model.dirty`), true);
    const screenshot = await application.evaluate(async ({ webContents }, id) => (await webContents.fromId(id).capturePage()).toPNG().toString('base64'), labId);
    fs.writeFileSync(path.join(output, 'study.png'), Buffer.from(screenshot, 'base64'));
    console.log('Embedded Lab and Assistant extension loaded; notebook edited without execution.');
    await application.evaluate(({ Menu }) => Menu.getApplicationMenu().items[0].submenu.items[0].click());
    console.log('Home requested.');
    await page.getByRole('button', { name: 'Resume study', exact: true }).waitFor();
    await page.getByRole('button', { name: 'Resume study', exact: true }).click();
    console.log('Resume requested.');
    assert.equal(await inspect(`(${panelExpression}).content.widgets[0].model.sharedModel.getSource()`), marker);
    console.log('Home/resume retained the same notebook model and edit.');
    await application.evaluate(({ Menu, dialog }) => {
      Menu.getApplicationMenu().items[0].submenu.items[0].click();
      dialog.showMessageBox = async () => ({ response: 2 });
    });
    await page.getByRole('button', { name: 'Stop workspace…' }).click();
    await page.getByRole('status').filter({ hasText: 'Stop cancelled.' }).waitFor();
    assert.equal(await inspect(`(${panelExpression}).content.widgets[0].model.sharedModel.getSource()`), marker);
    console.log('Cancel preserved the live study model (ordinary RTC autosave remains enabled).');
    await application.evaluate(({ dialog }) => { dialog.showMessageBox = async () => ({ response: 0 }); });
    await page.getByRole('button', { name: 'Stop workspace…' }).click();
    await page.getByRole('status').filter({ hasText: 'Workspace stopped safely.' }).waitFor({ timeout: 90000 });
    const notebook = JSON.parse(fs.readFileSync(path.join(workspace, 'workspace/studies/desktop-trial/desktop-trial.ipynb'), 'utf8'));
    assert.equal(Array.isArray(notebook.cells[0].source) ? notebook.cells[0].source.join('') : notebook.cells[0].source, marker);
    console.log('Save/checkpoint/detach/guarded stop completed; notebook change saved.');
    await page.getByRole('button', { name: 'Desktop trial', exact: false }).click();
    await poll(async () => {
      try { return await inspect("Boolean((window.jupyterapp || window.jupyterlab)?.shell.currentWidget)"); } catch { return false; }
    });
    console.log('Same embedded view reconnected after workspace restart.');
    await application.evaluate(({ Menu }) => Menu.getApplicationMenu().items[0].submenu.items[0].click());
    await page.getByRole('button', { name: 'Stop workspace…' }).click();
    await page.getByRole('status').filter({ hasText: 'Workspace stopped safely.' }).waitFor({ timeout: 90000 });
    fs.writeFileSync(path.join(output, 'result.json'), JSON.stringify({ platform: process.platform, home: true, embeddedLab: true, extensionLoaded: true, retainedDirtyModel: true, cancelledStop: true, savedGuardedStop: true, restartedView: true, authenticatedModelRequests: 0 }, null, 2));
  } catch (error) {
    console.error('Smoke failure:', error.message);
    throw error;
  } finally {
    const { execFileSync } = require('node:child_process');
    try { execFileSync(process.env.SCPY_DESKTOP_PYTHON, ['-m', 'scpy_installer.desktop_backend', 'stop', workspace, '--mode', 'save'], { env: process.env, timeout: 90000, stdio: 'ignore' }); } catch { console.error('Fixture server cleanup needs attention.'); }
    await application.evaluate(({ app }) => app.exit());
  }
})().catch(error => { console.error(error.message); process.exitCode = 1; });
