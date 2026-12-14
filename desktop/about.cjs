const path = require('node:path');

async function showAbout(parent, {app, dialog, shell}) {
  const title = 'About SpectroChemPy Assistant';
  const {response} = await dialog.showMessageBox(parent, {
    type: 'info', title, message: 'SpectroChemPy Assistant v' + app.getVersion(),
    detail: [
      'A JupyterLab workspace for spectroscopy studies, notebooks and scientific decisions.',
      'SpectroChemPy contributors · CeCILL-B',
      'Built with JupyterLab Desktop (LabView) · BSD-3-Clause\n© 2015–2024 Project Jupyter Contributors',
      'Electron · Chromium · Python · uv'
    ].join('\n\n'),
    buttons: ['Close', app.isPackaged ? 'Show licenses' : 'Show notices in source folder'],
    defaultId: 0, cancelId: 0
  });
  if (response !== 1) return;
  if (!app.isPackaged) {
    shell.showItemInFolder(path.resolve(__dirname, '../THIRD_PARTY_NOTICES.md'));
    return;
  }
  const error = await shell.openPath(path.join(app.getAppPath(), 'licenses'));
  if (error) dialog.showErrorBox(title, 'Could not open the licenses folder. ' + error);
}

module.exports = {showAbout};
