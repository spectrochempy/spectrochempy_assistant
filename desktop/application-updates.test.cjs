const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const path=require('node:path');
const os=require('node:os');
const crypto=require('node:crypto');
const {applicationUpdates,chooseRelease,compareVersions,installerSuffix}=require('./application-updates.cjs');

const bytes=Buffer.from('fixture installer, never executable');
const hash=crypto.createHash('sha256').update(bytes).digest('hex');
function release(version='0.2.0',changes={}) {
 const name=`spectrochempy_assistant_${version}_linux_amd64.deb`;
 const sums=Buffer.from(`${hash}  ${name}\n`);
 return {tag_name:'spectrochempy_assistant-v'+version,published_at:'2026-12-11T00:00:00Z',draft:false,prerelease:version.includes('-'),
  assets:[{id:1,name,size:bytes.length,digest:'sha256:'+hash},{id:2,name:'SHA256SUMS',size:sums.length}],...changes};
}
test('release selection separates drafts and prereleases and never downgrades local previews',()=>{
 const releases=[release('1.0.0',{draft:true}),release('0.2.0-rc.1'),release('0.1.1')];
 assert.equal(chooseRelease(releases,'0.1.0','linux','x64',false).version,'0.1.1');
 assert.equal(chooseRelease(releases,'0.1.0','linux','x64',true).version,'0.2.0-rc.1');
 assert.equal(chooseRelease([release('0.1.0-alpha.2')],'0.1.0-alpha.2.local.20261211.5','linux','x64',true),null);
 assert.ok(compareVersions('1.0.0','1.0.0-rc.9')>0);
});
test('native targets never fall back to another architecture or an arbitrary asset',()=>{
 for(const [platform,arch,suffix] of [['linux','x64','linux_amd64.deb'],['linux','arm64','linux_arm64.deb'],['win32','arm64','win_arm64.exe'],['win32','x64','win_x64.exe'],['darwin','x64','mac_x64.dmg'],['darwin','arm64','mac_arm64.dmg']]) assert.equal(installerSuffix(platform,arch),suffix);
 assert.equal(chooseRelease([release()],'0.1.0','darwin','arm64',true).asset,null);
 assert.equal(chooseRelease([release()],'0.1.0','linux','arm64',true).asset,null);
});
test('RPM updates require the correct format and architecture',()=>{
 const candidate=release();
 const rpm={...candidate.assets[0],id:3,name:'spectrochempy_assistant_0.2.0_linux_x86_64.rpm'};
 assert.equal(chooseRelease([candidate],'0.1.0','linux','x64',false,'rpm').asset,null);
 candidate.assets.push(rpm);
 assert.equal(chooseRelease([candidate],'0.1.0','linux','x64',false,'rpm').asset,rpm);
 assert.equal(chooseRelease([candidate],'0.1.0','linux','x64',false).asset.id,1);
 assert.equal(installerSuffix('linux','arm64','rpm'),undefined);
});
async function fixture(t,{badChecksum=false,missingChecksum=false,transportError=false,appImage=false,corruptBytes=false}={}) {
 const directory=await fs.mkdtemp(path.join(os.tmpdir(),'scpy-update-test-'));t.after(()=>fs.rm(directory,{recursive:true,force:true}));
 const candidate=release();
 if(appImage) candidate.assets[0].name='spectrochempy_assistant_0.2.0_linux_x64.AppImage';
 const transport={releases:async()=>{if(transportError)throw Error('Offline or private release unavailable');return [candidate];},
 asset:async(asset,file)=>fs.writeFile(file,asset.id===1?(corruptBytes?Buffer.alloc(bytes.length):bytes):missingChecksum?'':`${badChecksum?'0'.repeat(64):hash}  ${candidate.assets[0].name}\n`)};
 const updater=applicationUpdates({version:'0.1.0',platform:'linux',arch:'x64',linuxPackage:appImage?'AppImage':'deb',directory,transport});
 return {updater,directory};
}
test('checking is read-only and network errors do not claim up-to-date status',async t=>{
 const {updater,directory}=await fixture(t,{transportError:true});
 const state=await updater.check(true);assert.match(state.error,/unavailable/);assert.equal(state.canDownload,false);
 assert.deepEqual(await fs.readdir(directory),[]);
});
test('download verifies checksum and rechecks the file before installer handoff',async t=>{
 const {updater}=await fixture(t);await updater.check(true);assert.equal((await updater.download()).downloaded,true);
 const file=await updater.installer();assert.deepEqual(await fs.readFile(file),bytes);
 await updater.check(true);assert.equal(updater.snapshot().downloaded,true);
 await fs.writeFile(file,'tampered');await assert.rejects(updater.installer(),/changed/);
});
for(const kind of ['badChecksum','missingChecksum'])test(`${kind} prevents installer handoff and removes incomplete download`,async t=>{
 const {updater,directory}=await fixture(t,{[kind]:true});await updater.check(true);
 await assert.rejects(updater.download(),/checksums disagree|checksum does not identify/);
 await assert.rejects(updater.installer(),/first/);assert.deepEqual(await fs.readdir(directory),[]);
});
test('disabling a prerelease channel clears a prepared candidate',async t=>{
 const {updater}=await fixture(t);await updater.check(true);updater.invalidate();assert.equal(updater.snapshot().canDownload,false);
});
test('corrupted installer bytes are rejected even with the expected download length',async t=>{
 const {updater,directory}=await fixture(t,{corruptBytes:true});await updater.check(true);
 await assert.rejects(updater.download(),/verification failed/);assert.deepEqual(await fs.readdir(directory),[]);
});

test('portable updates stay portable and require verified executable downloads',async t=>{
 assert.equal(chooseRelease([release()],'0.1.0','linux','x64',false,'AppImage').asset,null);
 assert.equal(installerSuffix('linux','arm64','AppImage'),undefined);
 const {updater}=await fixture(t,{appImage:true});
 assert.equal((await updater.check(false)).canDownload,true);
 await updater.download();
 const file=await updater.installer();
 assert.match(file,/linux_x64\.AppImage$/);
 if(process.platform!=='win32') assert.equal((await fs.stat(file)).mode & 0o777,0o700);
});

test('the 0.2 alpha upgrades the 0.1 beta on the prerelease channel',()=>{
  const releases=[release('0.2.0-alpha.1'),release('0.1.0-beta.3')];
  const next=chooseRelease(releases,'0.1.0-beta.3','linux','x64',true);
  assert.equal(next.version,'0.2.0-alpha.1');
  assert.equal(next.asset.name,'spectrochempy_assistant_0.2.0-alpha.1_linux_amd64.deb');
  assert.equal(chooseRelease(releases,'0.1.0-beta.3','linux','x64',false),null);
});
