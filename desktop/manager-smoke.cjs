const path = require('node:path');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const upstream = process.env.SCPY_JLD_SOURCE;
const python = process.env.SCPY_DESKTOP_PYTHON;
const output = process.env.SCPY_DESKTOP_SMOKE_OUTPUT;
const workspace = process.env.SCPY_DESKTOP_WORKSPACE;
if (!python || /\s/.test(python) || !output || !workspace || !process.env.SCPY_DESKTOP_PROFILE) throw new Error('Use an explicitly disposable Linux profile/workspace and an absolute Python path without whitespace.');
const { _electron } = require(path.join(upstream, 'node_modules', 'playwright'));
fs.mkdirSync(output, { recursive: true });
const helper = path.resolve(output, 'manager-python');
const evidence = path.resolve(output, 'manager-window.json');
fs.writeFileSync(helper, `#!${python}
import json, os, sys
if sys.argv[1:4] == ['-m', 'scpy_installer.desktop_backend', 'manage']:
    import tkinter as tk
    from scpy_installer import app, desktop_backend
    original = app.graphical
    def graphical(**kwargs):
        callback = kwargs.pop('on_ready')
        def ready():
            window = tk._default_root
            def widgets(parent):
                yield parent
                for child in parent.winfo_children(): yield from widgets(child)
            texts, values = [], []
            for widget in widgets(window):
                try: texts.append(str(widget.cget('text')))
                except tk.TclError: pass
                try:
                    variable = widget.cget('textvariable')
                    if variable: values.append(str(window.getvar(str(variable))))
                except tk.TclError: pass
            with open(${JSON.stringify(evidence)}, 'w') as stream:
                json.dump({'workspace': str(kwargs['initial_root']) in values, 'scientific_software': 'Scientific software…' in texts, 'preferences': 'SpectroChemPy preferences…' in texts, 'recovery': 'Restore previous software...' in texts}, stream)
            callback()
            window.after(1500, window.destroy)
        return original(**kwargs, on_ready=ready)
    app.graphical = graphical
    sys.argv = ['desktop_backend', *sys.argv[3:]]
    sys.exit(desktop_backend.main())
os.execv(${JSON.stringify(python)}, [${JSON.stringify(python)}, *sys.argv[1:]])
`, {mode:0o700});

(async () => {
  const application = await _electron.launch({ executablePath:path.join(upstream,'node_modules/electron/dist/electron'), args:['--no-sandbox',__dirname], env:{...process.env,SCPY_DESKTOP_PYTHON:helper}, timeout:30000 });
  try {
    const page = await application.firstWindow();
    await page.getByRole('button', {name:'Workspace settings…'}).waitFor({timeout:60000});
    await page.waitForFunction(() => !document.getElementById('manage').disabled, null, {timeout:60000});
    await page.evaluate(() => document.getElementById('manage').click());
    await page.waitForFunction(()=>!document.getElementById('refresh-settings').disabled);
    await page.locator('[data-panel="workspace"]').click();
    await page.getByText('Advanced maintenance',{exact:true}).click();
    await page.locator('#legacy-configurator').click();
    await page.getByRole('status').filter({hasText:'Software manager opened'}).waitFor({timeout:45000});
    const expected = JSON.parse(fs.readFileSync(evidence,'utf8'));
    assert.deepEqual(expected,{workspace:true,scientific_software:true,preferences:true,recovery:true});
    await page.waitForFunction(() => document.getElementById('status').textContent === '', null, {timeout:30000});
    assert.match(await page.locator('#versions').textContent(), /spectrochempy/);
    fs.writeFileSync(path.join(output,'manager-result.json'),JSON.stringify({platform:process.platform,nativeWindow:true,correctWorkspace:true,readyHandshake:true,versionsRefreshed:true,softwareChanges:0},null,2));
    console.log('Desktop opened the real software manager on the selected fixture workspace, confirmed readiness and refreshed versions on normal close.');
  } finally {await application.close();}
})().catch(error=>{console.error(error.message);process.exitCode=1;});
