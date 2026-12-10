const {test}=require('node:test');
const assert=require('node:assert/strict');
const {updateInstalledExtension}=require('./plugin-update.js');
for(const source of ['wheel','direct','project']) test(`replacement source reaches mutation only after selection: ${source}`,async()=>{
 let mutation;
 const bridge={pickPlugin:async()=>'/new/plugin.whl',pickFolder:async purpose=>{assert.equal(purpose,'plugin');return '/new/project';}};
 const result=await updateInstalledExtension({id:'example-plugin',source},'plugins',bridge,async(action,values)=>{mutation={action,values};return 'complete';});
 assert.equal(result,'complete');
 assert.deepEqual(mutation,{action:'extension',values:{kind:'plugins',component:'example-plugin',action:'update',source:source==='project'?'/new/project':'/new/plugin.whl'}});
});
for(const source of ['wheel','direct','project']) test(`cancel replacement picker leaves software untouched: ${source}`,async()=>{
 const result=await updateInstalledExtension({id:'example-plugin',source},'plugins',{pickPlugin:async()=>null,pickFolder:async()=>null},()=>assert.fail('cancelled selection must not request restart or mutation'));
 assert.match(result,/cancelled/);
});
test('PyPI plugin update needs no local replacement picker',async()=>{
 const result=await updateInstalledExtension({id:'example-plugin',source:'PyPI'},'plugins',{},async(action,values)=>{assert.equal(values.source,undefined);return 'complete';});
 assert.equal(result,'complete');
});
