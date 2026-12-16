const path = require('node:path');

function runtime(app, resources, directory, env = process.env) {
  if (app.isPackaged) return {
    upstream: path.join(directory, 'upstream'),
    executable: path.join(resources, 'controller', 'SCPY-Desktop-Controller' + (process.platform === 'win32' ? '.exe' : '')),
    prefix: [],
  };
  if (!env.SCPY_JLD_SOURCE || !env.SCPY_DESKTOP_PYTHON) throw new Error('Start the source application using scripts/desktop.py.');
  return {upstream: env.SCPY_JLD_SOURCE, executable: env.SCPY_DESKTOP_PYTHON, prefix: ['-m', 'scpy_installer.desktop_backend']};
}

module.exports = {runtime};

async function localSource(name, src, packageName) {
  const fs = require('node:fs/promises');
  const cwd = path.dirname(src);
  try {
    await fs.access(path.join(src, packageName, '__init__.py'));
  } catch {
    return {name, src, missing: true};
  }
  try {
    await fs.access(path.join(cwd, '.git'));
    const git = require('node:util').promisify(require('node:child_process').execFile);
    const {stdout} = await git('git', [
      '--no-optional-locks', '-c', 'core.fsmonitor=false', 'status',
      '--porcelain=v2', '--branch', '--untracked-files=normal', '--ignore-submodules=all'
    ], {cwd, timeout: 2500, windowsHide: true});
    const head = /^# branch\.head (.+)$/m.exec(stdout)?.[1];
    const commit = /^# branch\.oid ([a-f0-9]{7,})$/m.exec(stdout)?.[1];
    if (!head || !commit) return {name, src};
    return {name, src, branch: head === '(detached)' ? 'Detached HEAD' : head,
      commit: commit.slice(0, 9), modified: /^[12u?] /m.test(stdout)};
  } catch {
    // The local package can still be imported without Git or a working Xcode.
    return {name, src};
  }
}

async function devSources(app, root, env = process.env) {
  if (app.isPackaged || !root || root !== env.SCPY_DESKTOP_WORKSPACE || !env.SCPY_DEV_KERNEL_SPEC) return [];
  // Only the Dev launcher's private kernelspec supplies paths, never the renderer.
  const spec = JSON.parse(await require('node:fs/promises').readFile(env.SCPY_DEV_KERNEL_SPEC, 'utf8'));
  const [core, nmr] = spec.env.PYTHONPATH.split(path.delimiter);
  if (!path.isAbsolute(core) || (nmr && !path.isAbsolute(nmr))) throw new Error('Invalid Dev sources');
  const rows = [localSource('Core', core, 'spectrochempy')];
  if (nmr) rows.push(localSource('NMR', nmr, 'spectrochempy_nmr'));
  return Promise.all(rows);
}

module.exports.devSources = devSources;
