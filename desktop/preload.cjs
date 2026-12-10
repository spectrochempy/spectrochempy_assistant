const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('assistant', Object.freeze({
  status: () => ipcRenderer.invoke('scpy:status'),
  chooseWorkspace: () => ipcRenderer.invoke('scpy:choose-workspace'),
  openStudy: name => ipcRenderer.invoke('scpy:open-study', name),
  createStudy: title => ipcRenderer.invoke('scpy:create-study', title),
  manageSoftware: () => ipcRenderer.invoke('scpy:manage-software'),
  resumeStudy: () => ipcRenderer.invoke('scpy:resume-study'),
  stopWorkspace: () => ipcRenderer.invoke('scpy:stop-workspace'),
  onHome: callback => ipcRenderer.on('scpy:home', () => callback())
}));
