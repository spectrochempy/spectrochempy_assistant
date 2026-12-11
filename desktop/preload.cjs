const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('assistant', Object.freeze({
  status: () => ipcRenderer.invoke('scpy:status'),
  chooseWorkspace: () => ipcRenderer.invoke('scpy:choose-workspace'),
  openStudy: name => ipcRenderer.invoke('scpy:open-study', name),
  createStudy: (title, demo, galleryId) => ipcRenderer.invoke('scpy:create-study', title, demo, galleryId),
  pickStudy: () => ipcRenderer.invoke('scpy:pick-study'),
  setTheme: theme => ipcRenderer.invoke('scpy:theme', theme),
  examples: () => ipcRenderer.invoke('scpy:examples'),
  openResource: key => ipcRenderer.invoke('scpy:resource', key),
  prepareGalleryImport: () => ipcRenderer.invoke('scpy:prepare-gallery-import'),
  resourceAction: (action, draftId) => ipcRenderer.invoke('scpy:resource-action', action, draftId),
  onResourceView: callback => ipcRenderer.on('scpy:resource-view', (_event, state, resumeDialog) => callback(state, resumeDialog)),
  manageSoftware: () => ipcRenderer.invoke('scpy:manage-software'),
  resumeStudy: () => ipcRenderer.invoke('scpy:resume-study'),
  stopWorkspace: () => ipcRenderer.invoke('scpy:stop-workspace'),
  copyConnection: () => ipcRenderer.invoke('scpy:copy-connection'),
  settings: (action, values) => ipcRenderer.invoke('scpy:settings', action, values),
  updates: (action, values) => ipcRenderer.invoke('scpy:updates', action, values),
  updateStatus: check => ipcRenderer.invoke('scpy:update-status', check),
  pickFolder: purpose => ipcRenderer.invoke('scpy:pick-folder', purpose),
  pickPlugin: () => ipcRenderer.invoke('scpy:pick-plugin'),
  configureJupyternaut: () => ipcRenderer.invoke('scpy:configure-jupyternaut'),
  onSettings: callback => ipcRenderer.on('scpy:settings', (_, panel) => callback(panel)),
  onProgress: callback => ipcRenderer.on('scpy:progress', (_event, text) => callback(text)),
  onRefresh: callback => ipcRenderer.on('scpy:refresh', () => callback()),
  onHome: callback => ipcRenderer.on('scpy:home', () => callback())
}));
