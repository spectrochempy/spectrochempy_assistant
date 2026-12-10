function loadLab(lab, timeout = 120000) {
  return new Promise((resolve, reject) => {
    const contents = lab.view.webContents;
    const cleanup = () => {
      clearTimeout(timer);
      contents.removeListener('did-finish-load', loaded);
      contents.removeListener('did-fail-load', failed);
    };
    const loaded = () => { cleanup(); resolve(); };
    const failed = (_event, code, _description, _url, isMainFrame) => {
      if (isMainFrame && code !== -3) {
        cleanup();
        reject(new Error('Embedded JupyterLab failed to load. Select the study to retry.'));
      }
    };
    const timer = setTimeout(() => {
      cleanup();
      reject(new Error('Embedded JupyterLab took too long to load. Select the study to retry or open Manage software.'));
    }, timeout);
    contents.once('did-finish-load', loaded);
    contents.on('did-fail-load', failed);
    try { lab.load(() => {}); } catch (error) { cleanup(); reject(error); }
  });
}

function withTimeout(operation, timeout, message) {
  let timer;
  const expired = new Promise((_resolve, reject) => {
    timer = setTimeout(() => reject(new Error(message)), timeout);
  });
  return Promise.race([operation, expired]).finally(() => clearTimeout(timer));
}

module.exports = { loadLab, withTimeout };
