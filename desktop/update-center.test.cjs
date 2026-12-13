const {test}=require('node:test');
const assert=require('node:assert/strict');
const {updateCenter}=require('./update-center.cjs');
function fixture(overrides={}) {
 const calls=[];let prefs={automatic:true,prereleases:true};
 const application={snapshot:()=>({installed:'0.1.0',available:'0.2.0'}),check:async()=>{calls.push('check-app');},download:async()=>{calls.push('download');},installer:async()=>'/verified/installer.deb',invalidate:()=>calls.push('invalidate')};
 const service=updateCenter({application,preferences:()=>prefs,savePreferences:value=>{prefs=value;},
 workspaceCheck:async root=>({components:[{package:'spectrochempy',title:'SpectroChemPy',installed:'1.4.0',channel:'stable',needs_update:true,newer_available:true,available:'1.5.0'}]}),
 workspaceInstall:async selections=>{calls.push(selections);return {message:'updated'};},
 confirmInstall:async()=>true,stopWorkspaces:async()=>true,openInstaller:async()=>{calls.push('open');return '';},quit:()=>calls.push('quit'),...overrides});
 return {service,calls};
}
test('background check only reads and keeps each workspace result separate',async()=>{
 const {service,calls}=fixture();assert.equal((await service.execute('check',{},'/one')).count,2);
 assert.equal((await service.execute('snapshot',{},'/two')).workspace,undefined);
 assert.deepEqual(calls,['check-app']);
});
test('workspace error does not hide an application update',async()=>{
 const {service}=fixture({workspaceCheck:async()=>{throw Error('environment unavailable');}});
 const value=await service.execute('check',{},'/one');assert.equal(value.count,1);assert.match(value.workspace.error,/unavailable/);
});
test('only checked eligible components can be passed to the existing guarded workspace installer',async()=>{
 const {service,calls}=fixture();await service.execute('check',{},'/one');
 await assert.rejects(service.execute('install-workspace',{packages:['other']},'/one'),/Check this workspace/);
 await assert.rejects(service.execute('install-workspace',{packages:['spectrochempy']},'/two'),/Check this workspace/);
 await service.execute('install-workspace',{packages:['spectrochempy']},'/one');
 assert.deepEqual(calls.at(-1),{spectrochempy:{channel:'stable'}});
});
for(const stage of ['confirm','stop','open-error'])test(`application handoff preserves Assistant after ${stage}`,async()=>{
 const overrides=stage==='confirm'?{confirmInstall:async()=>false}:stage==='stop'?{stopWorkspaces:async()=>false}:{openInstaller:async()=> 'no installer association'};
 const {service,calls}=fixture(overrides);
 if(stage==='open-error')await assert.rejects(service.execute('install-application'),/remains open/);else assert.match((await service.execute('install-application')).message,/cancelled/);
 assert.ok(!calls.includes('open'));assert.ok(!calls.includes('quit'));
});
test('application handoff verifies again after save dialogs and quits only after OS accepts it',async()=>{
 const {service,calls}=fixture();await service.execute('install-application');assert.deepEqual(calls,['open','quit']);
 let verification=0;
 const changed=fixture({application:{snapshot:()=>({}),installer:async()=>{if(++verification===2)throw Error('tampered');return '/verified';}}});
 await assert.rejects(changed.service.execute('install-application'),/tampered/);assert.deepEqual(changed.calls,[]);
});
test('notification preferences do not install anything and reject malformed input',async()=>{
 const {service,calls}=fixture();await service.execute('preferences',{automatic:false,prereleases:false});assert.deepEqual(calls,['invalidate']);
 await assert.rejects(service.execute('preferences',{automatic:'yes'}),/preferences/);
 await assert.rejects(service.execute('download',null),/supported/);
});
for(const changed of [{channel:'pinned'},{channel:'rc'},{installed:'0.9.0'},{source_change:true}])test(`changed workspace policy or restore rejects cached update: ${JSON.stringify(changed)}`,async()=>{
 let current={package:'spectrochempy',title:'SpectroChemPy',installed:'1.4.0',channel:'stable',needs_update:true,newer_available:true,available:'1.5.0'};
 const {service,calls}=fixture({workspaceCheck:async()=>({components:[{...current}]})});
 await service.execute('check',{},'/one');current={...current,...changed};
 await assert.rejects(service.execute('install-workspace',{packages:['spectrochempy']},'/one'),/may have changed/);
 assert.deepEqual(calls,['check-app']);
});
test('software mutations invalidate notification cache before the next page refresh',async()=>{
 const {service,calls}=fixture();await service.execute('check',{},'/one');service.invalidate('/one');
 assert.equal((await service.execute('snapshot',{},'/one')).workspace,undefined);
 await assert.rejects(service.execute('install-workspace',{packages:['spectrochempy']},'/one'),/Check this workspace/);
 assert.deepEqual(calls,['check-app']);
});
test('notification identities accompany the request through the guarded installer',async()=>{
 let received;
 const row={package:'spectrochempy',title:'SpectroChemPy',installed:'1.4.0',channel:'stable',needs_update:true,newer_available:true,available:'1.5.0'};
 const {service}=fixture({workspaceCheck:async()=>({workspace_revision:'a'.repeat(64),components:[row]}),workspaceInstall:async (selections,expected)=>{received=expected;return {message:'updated'};}});
 await service.execute('check',{},'/one');await service.execute('install-workspace',{packages:['spectrochempy']},'/one');
 assert.deepEqual(received,{workspace_revision:'a'.repeat(64),components:{spectrochempy:{installed:'1.4.0',channel:'stable',available:'1.5.0',revision:null}}});
});
test('showing an AppImage leaves workspaces and Assistant open',async()=>{
 const file='/verified/Assistant.AppImage';
 const {service,calls}=fixture({
   application:{snapshot:()=>({}),installer:async()=>file},
   revealInstaller:value=>calls.push(value),
   confirmInstall:async()=>assert.fail(),stopWorkspaces:async()=>assert.fail(),
 });
 await service.execute('install-application');
 assert.deepEqual(calls,[file]);
});

test('Latest startup checks only notify for the selected workspace',async()=>{
 const {service,calls}=fixture({workspaceCheck:async(root,latest)=>{
   assert.equal(root,'/trial');assert.equal(latest,true);
   return {components:[{package:'spectrochempy',channel:'latest',installed:'1',needs_update:true,newer_available:true}]};
 }});
 assert.equal((await service.execute('latest',{},'/trial')).workspace.components[0].channel,'latest');
 assert.deepEqual(calls,[]);
});
