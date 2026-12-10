// Disposable real-kernel lifecycle regression: no notebook cells or model calls.
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const upstream=process.env.SCPY_JLD_SOURCE;
const root=process.env.SCPY_DESKTOP_WORKSPACE;
const profile=process.env.SCPY_DESKTOP_PROFILE;
const output=process.env.SCPY_DESKTOP_SMOKE_OUTPUT;
if(!root||!profile||!output) throw Error('Use an explicit disposable fixture/profile/output.');
if(fs.existsSync(profile)) throw Error('Choose a fresh profile.');
const {_electron}=require(path.join(upstream,'node_modules/playwright'));
const chat="[...(window.jupyterapp||window.jupyterlab).shell.widgets('right')].find(widget=>widget.hasClass('scpy-study-chat'))";
const draft='Disposable recovered draft';
let application;
async function poll(fn,timeout=150000){const end=Date.now()+timeout;while(Date.now()<end){const value=await fn();if(value)return value;await new Promise(r=>setTimeout(r,200));}throw Error('Recovery trial timed out.');}
async function inspect(source){return application.evaluate(({webContents},source)=>{
 const view=webContents.getAllWebContents().find(item=>{try{return new URL(item.getURL()).hostname==='127.0.0.1';}catch{return false;}});
 return view.executeJavaScript(source);
},source);}
async function launch(){
 application=await _electron.launch({executablePath:path.join(upstream,'node_modules/electron/dist/electron'),args:['--no-sandbox',__dirname],env:{...process.env}});
 const page=await application.firstWindow();
 await page.waitForFunction(()=>document.querySelector('button.study')&&!document.getElementById('create').disabled);
 await application.evaluate(({dialog})=>{global.fixtureWarnings=0;global.fixtureError=null;dialog.showMessageBox=async(_win,options)=>{if(options.title==='Previous draft recovery unavailable')global.fixtureWarnings++;return {response:0};};dialog.showErrorBox=(_title,message)=>{global.fixtureError=message;};});
 return page;
}
async function open(page){
 await page.getByRole('button',{name:/Receipt trial/}).click();
 await poll(()=>page.locator('#create').isEnabled());
 assert.equal(await page.locator('#status').textContent(),'');
 await poll(()=>inspect("Boolean([...document.querySelectorAll('#scpy-assistant-panel button')].find(b=>b.textContent==='Open study chat'&&!b.disabled))"));
 await inspect("[...document.querySelectorAll('#scpy-assistant-panel button')].find(b=>b.textContent==='Open study chat').click()");
 await poll(()=>inspect(`Boolean((${chat})?.content?.model?.input)`));
 await inspect(`(${chat}).content.model.ready`);
 await poll(()=>inspect("fetch('/api/kernels').then(r=>r.json()).then(k=>k.every(i=>i.execution_state==='idle'&&i.last_activity))"));
}
async function quit(){
 const child=application.process();let timer;
 const exited=new Promise((resolve,reject)=>{child.once('exit',resolve);timer=setTimeout(async()=>{
   let detail;try{detail=await application.evaluate(()=>global.fixtureError);}catch{}
   reject(Error('Guarded Quit failed: '+detail));
 },90000);});
 await application.evaluate(({BrowserWindow})=>BrowserWindow.getAllWindows()[0].close());
 try{await exited;}finally{clearTimeout(timer);}
 assert.equal(child.exitCode,0);application=null;
}
(async()=>{
 fs.mkdirSync(output,{recursive:true});fs.mkdirSync(profile,{recursive:true});
 const missing='z'.repeat(32);
 fs.writeFileSync(path.join(profile,'workspace.json'),JSON.stringify({root,recoveries:{[root]:missing}}));
 let page=await launch();
 await application.evaluate(({dialog})=>{dialog.showMessageBox=async()=>({response:1});});
 await page.getByRole('button',{name:/Receipt trial/}).click();
 await poll(()=>page.locator('#create').isEnabled());
 assert.match(await page.locator('#status').textContent(),/cancelled/);
 assert.equal(JSON.parse(fs.readFileSync(path.join(profile,'workspace.json'))).recoveries[root],missing);
 await application.evaluate(({dialog})=>{dialog.showMessageBox=async(_win,options)=>{if(options.title==='Previous draft recovery unavailable')global.fixtureWarnings++;return {response:0};};});
 await open(page);
 await inspect(`(${chat}).content.model.input.value=${JSON.stringify(draft)}`);
 await quit();
 page=await launch();await open(page);
 await poll(()=>inspect(`(${chat}).content.model.input.value===${JSON.stringify(draft)}`));
 const saved=JSON.parse(fs.readFileSync(path.join(profile,'workspace.json')));
 const receipt=path.join(root,'config/runtime/scpy-restart',saved.recoveries[root]+'.json');
 assert.deepEqual(JSON.parse(fs.readFileSync(receipt)).inputs,{});
 // The user explicitly shuts Lab down only after clearing this fixture draft.
 await inspect(`(${chat}).content.model.input.value=''`);
 await inspect("fetch('/api/shutdown',{method:'POST',credentials:'same-origin',headers:{'X-XSRFToken':decodeURIComponent(document.cookie.split('; ').find(x=>x.startsWith('_xsrf=')).slice(6))}}).then(r=>{if(!r.ok)throw Error('Fixture shutdown failed');return true;})");
 await poll(()=>!fs.readdirSync(path.join(root,'config/runtime')).some(name=>/^jpserver-[0-9]+\.json$/.test(name)));
 await quit();
 page=await launch();await open(page);
 assert.equal(await application.evaluate(()=>global.fixtureWarnings),0);
 assert.equal(await inspect(`(${chat}).content.model.input.value`),'');
 await page.screenshot({path:path.join(output,'home-after-reopen.png')});
 await quit();
 fs.writeFileSync(path.join(output,'result.json'),JSON.stringify({missingCancelPreservedReference:true,missingContinueArchivedReference:true,draftRestored:true,consumedReceiptRetainedWithoutDraft:true,externalShutdownThenReopenQuit:true,applicationProcesses:3,notebookExecutions:0,modelMessages:0},null,2));
 console.log('Missing recovery Cancel/Continue, consumed receipt, external shutdown and three-process Quit passed.');
})().catch(error=>{console.error(error.stack);process.exitCode=1;}).finally(async()=>{
 if(application) await application.evaluate(({app})=>app.exit()).catch(()=>{});
});
