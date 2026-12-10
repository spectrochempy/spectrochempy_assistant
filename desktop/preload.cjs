const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('assistant', Object.freeze({
  status: () => ipcRenderer.invoke('scpy:status'),
  chooseWorkspace: () => ipcRenderer.invoke('scpy:choose-workspace'),
  openStudy: name => ipcRenderer.invoke('scpy:open-study', name),
  createStudy: title => ipcRenderer.invoke('scpy:create-study', title),
  manageSoftware: () => ipcRenderer.invoke('scpy:manage-software'),
  resumeStudy: () => ipcRenderer.invoke('scpy:resume-study'),
  stopWorkspace: () => ipcRenderer.invoke('scpy:stop-workspace'),
  copyConnection: () => ipcRenderer.invoke('scpy:copy-connection'),
  settings: (action, values) => ipcRenderer.invoke('scpy:settings', action, values),
  pickFolder: purpose => ipcRenderer.invoke('scpy:pick-folder', purpose),
  pickPlugin: () => ipcRenderer.invoke('scpy:pick-plugin'),
  onSettings: callback => ipcRenderer.on('scpy:settings', () => callback()),
  onProgress: callback => ipcRenderer.on('scpy:progress', (_event, text) => callback(text)),
  onRefresh: callback => ipcRenderer.on('scpy:refresh', () => callback()),
  onHome: callback => ipcRenderer.on('scpy:home', () => callback())
}));
