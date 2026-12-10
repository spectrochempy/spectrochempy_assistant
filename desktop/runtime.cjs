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
