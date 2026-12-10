// Isolated regression for File -> Shut Down followed by Desktop Quit.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const upstream = process.env.SCPY_JLD_SOURCE;
const root = process.env.SCPY_DESKTOP_WORKSPACE;
const output = process.env.SCPY_DESKTOP_SMOKE_OUTPUT;
if (!root || !output || !process.env.SCPY_DESKTOP_PROFILE) throw Error('Use an explicitly disposable fixture and profile.');
const {_electron} = require(path.join(upstream,'node_modules/playwright'));
let application;
async function poll(fn, timeout=120000) {
  const deadline=Date.now()+timeout;
  while (Date.now()<deadline) {if (await fn()) return; await new Promise(resolve=>setTimeout(resolve,200));}
  throw Error('External shutdown trial timed out.');
}
(async()=>{
  fs.mkdirSync(output,{recursive:true});
  application=await _electron.launch({executablePath:path.join(upstream,'node_modules/electron/dist/electron'),args:['--no-sandbox',__dirname],env:{...process.env}});
  const page=await application.firstWindow();
  await page.waitForFunction(()=>document.querySelector('button.study') && !document.getElementById('create').disabled);
  await page.evaluate(()=>[...document.querySelectorAll('button.study')].find(button=>button.textContent.includes('Desktop trial')).click());
  await poll(()=>page.locator('#create').isEnabled());
  const status=await page.locator('#status').textContent();
  assert.equal(status,'');
  const inspect=code=>application.evaluate(({webContents},source)=>{
    const view=webContents.getAllWebContents().find(item=>{try{return new URL(item.getURL()).hostname==='127.0.0.1';}catch{return false;}});
    return view.executeJavaScript(source);
  },code);
  await poll(()=>inspect("fetch('/api/kernels').then(r=>r.ok?r.json():null).then(k=>Array.isArray(k)&&k.every(item=>item.execution_state==='idle'&&item.last_activity))"));
  await inspect("fetch('/api/shutdown',{method:'POST',credentials:'same-origin',headers:{'X-XSRFToken':decodeURIComponent(document.cookie.split('; ').find(item=>item.startsWith('_xsrf=')).slice(6))}}).then(r=>{if(!r.ok)throw Error('Fixture shutdown failed');return true;})");
  await poll(()=>!fs.readdirSync(path.join(root,'config/runtime')).some(name=>/^jpserver-[0-9]+\.json$/.test(name)));
  await application.evaluate(({dialog})=>{global.fixturePrompts=0;dialog.showMessageBox=async()=>{global.fixturePrompts++;return {response:2};};dialog.showErrorBox=()=>{global.fixturePrompts++;};});
  const child=application.process();
  let timer;
  const exited=new Promise((resolve,reject)=>{child.once('exit',resolve);timer=setTimeout(()=>reject(Error('Desktop refused quit after external shutdown.')),30000);});
  await application.evaluate(({BrowserWindow})=>{BrowserWindow.getAllWindows()[0].close();});
  try {await exited;} finally {clearTimeout(timer);}
  assert.equal(child.exitCode,0);
  fs.writeFileSync(path.join(output,'result.json'),JSON.stringify({platform:process.platform,externalServerShutdown:true,desktopQuit:true,notebookExecutions:0,modelMessages:0},null,2));
  console.log('External JupyterLab shutdown followed by Desktop Quit passed.');
})().catch(error=>{console.error(error.message);process.exitCode=1;}).finally(async()=>{
  if(application && application.process().exitCode===null) await application.evaluate(({app})=>app.exit()).catch(()=>{});
});
