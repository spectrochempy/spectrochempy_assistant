const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const path=require('node:path');

async function fixture(automatic) {
 const nodes=new Map();const make=()=>({textContent:'',checked:false,disabled:false,dataset:{},replaceChildren(){},append(){},setAttribute(){}});
 const get=id=>{if(!nodes.has(id))nodes.set(id,make());return nodes.get(id);};
 const calls=[];const timers=[];const polls=[];let now=1000000000;
 const state={root:'',count:0,preferences:{automatic,prereleases:true},application:{installed:'0.1.0',canDownload:false,downloaded:false}};
 const window={assistant:{updateStatus:async check=>{calls.push(check);return structuredClone(state);},updates:async()=>assert.fail('background checks must not invoke a mutating action')}};
 class Clock extends Date {static now(){return now;}}
 const context=vm.createContext({window,document:{getElementById:get,createElement:make},busy:false,Date:Clock,
   controls:()=>window.updateUpdateControls?.(context.busy),setTimeout:cb=>timers.push(cb),setInterval:cb=>polls.push(cb)});
 vm.runInContext(fs.readFileSync(path.join(__dirname,'updates.js'),'utf8'),context);
 await new Promise(resolve=>setImmediate(resolve));
 async function tick(fn) {fn();await new Promise(resolve=>setImmediate(resolve));}
 return {nodes,calls,timers,polls,context,tick,advance:()=>{now+=6*60*60*1000+1;}};
}
test('notification opt-out prevents scheduled network checks',async()=>{
 const f=await fixture(false);await f.tick(f.timers[0]);await f.tick(f.polls[0]);assert.ok(f.calls.every(value=>value===false));
});
test('scheduled checks defer during a foreground operation and run no more than every six hours',async()=>{
 const f=await fixture(true);f.context.busy=true;await f.tick(f.timers[0]);assert.equal(f.calls.filter(Boolean).length,0);
 f.context.busy=false;await f.tick(f.polls[0]);assert.equal(f.calls.filter(Boolean).length,1);
 await f.tick(f.polls[0]);assert.equal(f.calls.filter(Boolean).length,1);
 f.advance();await f.tick(f.polls[0]);assert.equal(f.calls.filter(Boolean).length,2);
});
test('background refresh preserves unsaved notification preference edits',async()=>{
 const f=await fixture(true);const checkbox=f.nodes.get('updates-automatic');checkbox.checked=false;checkbox.onchange();
 await f.tick(f.timers[0]);assert.equal(checkbox.checked,false);
});
test('a separate Latest preference only schedules one workspace lookup when notifications are off',async()=>{
 const f=await fixture(false);
 f.context.window.assistant.updateStatus=async mode=>{
   f.calls.push(mode);
   return {root:'/sample',preferences:{automatic:false},application:{},workspace:mode==='latest'?{checked:'2026-01-01'}:undefined};
 };
 f.context.window.setUpdateWorkspace('/sample',true);
 await f.tick(f.timers.at(-1));await f.tick(f.polls[0]);
 assert.deepEqual(f.calls.filter(Boolean),['latest']);
});
test('a running study defers Latest once and leaves the update page idle',async()=>{
 const f=await fixture(false);
 let probes=0;
 const message='Latest updates deferred while JupyterLab is running.';
 const service=require('./update-center.cjs').updateCenter({
   application:{snapshot:()=>({})},preferences:()=>({automatic:false}),
   workspaceCheck:async()=>{probes++;return {message};}
 });
 f.context.window.assistant.updateStatus=mode=>service.execute(mode || 'snapshot',{},'/sample');
 f.context.window.setUpdateWorkspace('/sample',true);
 await f.tick(f.timers.at(-1));
 assert.equal(f.nodes.get('updates-checked').textContent,'Not checked yet');
 await f.tick(f.polls[0]);
 await f.tick(f.polls[0]);
 assert.equal(probes,1);
 assert.equal(f.nodes.get('workspace-update-status').textContent,message);
 assert.equal(f.nodes.get('updates-check').disabled,false);
});
