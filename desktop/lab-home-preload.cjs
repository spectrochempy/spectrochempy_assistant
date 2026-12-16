// Home switches views without unloading JupyterLab or exposing an Electron API.
if (process.isMainFrame && /^\/lab(?:\/|$)/.test(location.pathname)) {
  const { ipcRenderer } = require('electron');
  window.addEventListener('scpy-assistant:home', event => {
    event.preventDefault();
    ipcRenderer.send('scpy:lab-home');
  });
}
