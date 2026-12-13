const fs = require('node:fs/promises');
const path = require('node:path');
const crypto = require('node:crypto');
const {execFile, spawn} = require('node:child_process');
const {promisify} = require('node:util');
const {Readable} = require('node:stream');
const {pipeline} = require('node:stream/promises');
const {createReadStream} = require('node:fs');

const repository = 'spectrochempy/spectrochempy_assistant';
const apiBase = `repos/${repository}`;
const exec = promisify(execFile);
const maxInstaller = 1024 * 1024 * 1024;
const privateMessage = 'Release check unavailable. For this private prototype, GitHub CLI (gh) must already be signed in with repository access. Check your connection and try again. No GitHub token is stored by Assistant.';

// Release versions are controlled by our collector, not arbitrary package ranges.
function versionParts(value) {
  const match = /^(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta|rc)\.(\d+)(?:\.local\.[0-9.]+)?)?$/.exec(value || '');
  if (!match) return null;
  const result = [Number(match[1]), Number(match[2]), Number(match[3]), match[4] ? ['alpha','beta','rc'].indexOf(match[4]) : 3, Number(match[5] || 0)];
  return result.every(Number.isSafeInteger) ? result : null;
}
function compareVersions(left, right) {
  const a = versionParts(left), b = versionParts(right);
  if (!a || !b) throw new Error('Unsupported application version.');
  for (let i=0;i<a.length;i++) if (a[i] !== b[i]) return a[i] > b[i] ? 1 : -1;
  return 0;
}
function installerSuffix(platform, arch, appImage=false, rpm=false) {
  if (rpm) return platform === 'linux' && arch === 'x64' && !appImage ? 'linux_x86_64.rpm' : undefined;
  if (appImage) return platform === 'linux' && arch === 'x64' ? 'linux_x64.AppImage' : undefined;
  return { 'linux:x64':'linux_amd64.deb', 'linux:arm64':'linux_arm64.deb', 'win32:arm64':'win_arm64.exe', 'win32:x64':'win_x64.exe', 'darwin:x64':'mac_x64.dmg', 'darwin:arm64':'mac_arm64.dmg' }[`${platform}:${arch}`];
}
function chooseRelease(releases, current, platform, arch, prereleases, appImage=false, rpm=false) {
  const candidates = [];
  for (const release of releases) {
    const version = /^spectrochempy_assistant-v(.+)$/.exec(release.tag_name || '')?.[1];
    if (release.draft || !release.published_at || !versionParts(version)) continue;
    if (!prereleases && (release.prerelease || version.includes('-'))) continue;
    candidates.push({release,version});
  }
  candidates.sort((a,b)=>compareVersions(b.version,a.version));
  const selected = candidates[0];
  if (!selected || compareVersions(selected.version,current) <= 0) return null;
  const suffix = installerSuffix(platform,arch,appImage,rpm);
  const expected = `spectrochempy_assistant_${selected.version}_${suffix}`;
  const asset = selected.release.assets?.find(item=>suffix && item.name === expected);
  const sums = selected.release.assets?.find(item=>item.name === 'SHA256SUMS');
  const valid = item => item && Number.isSafeInteger(item.id) && item.id > 0 && Number.isSafeInteger(item.size) && item.size > 0;
  const installable = valid(asset) && asset.size <= maxInstaller && valid(sums) && sums.size <= 1024*1024;
  return {...selected,asset:installable ? asset : null,sums:installable ? sums : null};
}

async function publicResponse(endpoint, accept) {
  let url = new URL(`https://api.github.com/${endpoint}`);
  for (let i=0;i<5;i++) {
    const response = await fetch(url,{headers:{Accept:accept,'User-Agent':'SpectroChemPy-Assistant'},redirect:'manual',signal:AbortSignal.timeout(60000)});
    if ([301,302,303,307,308].includes(response.status)) {
      await response.body?.cancel();
      url = new URL(response.headers.get('location'),url);
      if (url.protocol !== 'https:' || url.username || url.password || !['api.github.com','github.com','release-assets.githubusercontent.com','objects.githubusercontent.com'].includes(url.hostname)) throw new Error('Unexpected release download redirect.');
      continue;
    }
    if (!response.ok || !response.body) throw new Error(privateMessage);
    return response;
  }
  throw new Error('Too many release download redirects.');
}

function githubTransport() {
  let authenticated = false;
  return {
    async releases() {
      const endpoint = `${apiBase}/releases?per_page=100`;
      try {
        const {stdout} = await exec('gh',['api','--hostname','github.com',endpoint],{timeout:30000,maxBuffer:8*1024*1024,windowsHide:true});
        const result = JSON.parse(stdout); if (!Array.isArray(result)) throw new Error();
        authenticated = true; return result;
      } catch {
        authenticated = false;
        try { const result = await (await publicResponse(endpoint,'application/vnd.github+json')).json(); if (!Array.isArray(result)) throw new Error(); return result; }
        catch {throw new Error(privateMessage);}
      }
    },
    async asset(asset, destination) {
      const endpoint = `${apiBase}/releases/assets/${asset.id}`;
      const handle = await fs.open(destination,'wx',0o600);
      const output = handle.createWriteStream();
      let size = 0;
      let child;
      let source;
      let completed;
      try {
        if (authenticated) {
          child = spawn('gh',['api','--hostname','github.com',endpoint,'-H','Accept: application/octet-stream'],{windowsHide:true,stdio:['ignore','pipe','ignore']});
          completed = new Promise((resolve,reject)=>{
            child.once('error',()=>reject(new Error('GitHub download could not start.')));
            child.once('close',code=>code===0 ? resolve() : reject(new Error('GitHub download failed. Check repository access and try again.')));
          });
          completed.catch(()=>{});
          source = child.stdout;
        } else source = Readable.fromWeb((await publicResponse(endpoint,'application/octet-stream')).body);
        source.on('data',chunk=>{size+=chunk.length;if(size>asset.size) source.destroy(new Error('Release download exceeds its expected size.'));});
        await pipeline(source,output,{signal:AbortSignal.timeout(10*60*1000)});
        if (completed) await completed;
        if (size !== asset.size) throw new Error('Incomplete release download.');
      } catch (error) {child?.kill(); output.destroy();await handle.close().catch(()=>{});await fs.rm(destination,{force:true});throw error;}
    },
  };
}

async function digest(file) {
  const stat = await fs.lstat(file);
  if (!stat.isFile() || stat.isSymbolicLink()) throw new Error('The downloaded installer is no longer a regular file.');
  const hash = crypto.createHash('sha256');
  for await (const chunk of createReadStream(file)) hash.update(chunk);
  return hash.digest('hex');
}

function applicationUpdates({version,platform=process.platform,arch=process.arch,appImage=platform === 'linux' && Boolean(process.env.APPIMAGE),rpm=false,directory,transport=githubTransport()}) {
  let selected;
  let downloaded;
  let checked;
  let error;
  function snapshot() {
    return {installed:version,appImage,available:selected?.version,checked,error,
      canDownload:Boolean(selected?.asset),downloaded:Boolean(downloaded),
      unsupported:selected && !selected.asset ? 'No compatible installer and checksum are available for this platform.' : undefined};
  }
  async function check(prereleases) {
    error = undefined; checked = new Date().toISOString();
    try {
      const next = chooseRelease(await transport.releases(),version,platform,arch,prereleases,appImage,rpm);
      if (next?.asset?.id !== selected?.asset?.id) downloaded = null;
      selected = next;
    } catch (failure) {selected=null;downloaded=null;error = failure.message;}
    return snapshot();
  }
  async function download() {
    if (!selected?.asset) throw new Error('Check for a compatible application update first.');
    downloaded = null;
    await fs.mkdir(directory,{recursive:true,mode:0o700});
    const folder = await fs.mkdtemp(path.join(directory,'release-'));
    try {
      const sums = path.join(folder,'SHA256SUMS');
      await transport.asset(selected.sums,sums);
      const lines = (await fs.readFile(sums,'utf8')).split(/\r?\n/);
      const matches = lines.map(line=>/^([a-fA-F0-9]{64}) [ *](.+)$/.exec(line)).filter(match=>match?.[2]===selected.asset.name);
      if (matches.length !== 1) throw new Error('The release checksum does not identify this installer.');
      const expected = matches[0][1].toLowerCase();
      if (selected.asset.digest && selected.asset.digest !== `sha256:${expected}`) throw new Error('GitHub and release checksums disagree.');
      const file = path.join(folder,selected.asset.name);
      await transport.asset(selected.asset,file);
      if ((await fs.stat(file)).size !== selected.asset.size || await digest(file) !== expected) throw new Error('Installer verification failed. Nothing was installed.');
      if (appImage) await fs.chmod(file,0o700);
      downloaded = {file,expected,version:selected.version};
      return snapshot();
    } catch (failure) {await fs.rm(folder,{recursive:true,force:true});throw failure;}
  }
  async function installer() {
    if (!downloaded) throw new Error('Download and verify the application update first.');
    if (await digest(downloaded.file) !== downloaded.expected) throw new Error('The installer changed after download. Download it again.');
    return downloaded.file;
  }
  function invalidate() {selected=null;downloaded=null;checked=undefined;error=undefined;}
  return {snapshot,check,download,installer,invalidate};
}
module.exports = {applicationUpdates,githubTransport,chooseRelease,compareVersions,installerSuffix};
