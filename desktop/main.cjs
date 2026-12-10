const { app, BrowserWindow, dialog, ipcMain, Menu } = require('electron');
const { execFile, spawn } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { pathToFileURL } = require('node:url');
const { loadLab, withTimeout } = require('./lifecycle.cjs');
const { checkpointFromURL } = require('./session-state.cjs');

app.setName('SpectroChemPy Assistant Prototype');
app.setPath('userData', process.env.SCPY_DESKTOP_PROFILE || path.join(app.getPath('appData'), 'spectrochempy-assistant-prototype'));
fs.mkdirSync(app.getPath('userData'), { recursive: true, mode: 0o700 });
const primaryInstance = app.requestSingleInstanceLock();
if (!primaryInstance) app.quit();
app.setAppLogsPath(path.join(app.getPath('userData'), 'logs'));
const stateFile = path.join(app.getPath('userData'), 'workspace.json');
const homeURL = pathToFileURL(path.join(__dirname, 'home.html')).href;
const upstream = process.env.SCPY_JLD_SOURCE;
const python = process.env.SCPY_DESKTOP_PYTHON;
if (!upstream || !python) throw new Error('Start this prototype using scripts/desktop.py.');
let state = { root: '', ports: {}, lastStudies: {}, recoveries: {}, chatDocuments: {} };
try { state = { ...state, ...JSON.parse(fs.readFileSync(stateFile, 'utf8')) }; } catch {}
if (process.env.SCPY_DESKTOP_WORKSPACE) state.root = process.env.SCPY_DESKTOP_WORKSPACE;
if (!state.ports || typeof state.ports !== 'object') state.ports = {};
for (const name of ['lastStudies', 'recoveries', 'chatDocuments']) {
  if (!state[name] || typeof state[name] !== 'object' || Array.isArray(state[name])) state[name] = {};
}
const sessions = new Map();
const sessionConfigs = new Map();
const failedLoads = new Set();
const managers = new Map();
let navigation = 0;
let win;
let active;
let busy = false;
let allowClose = false;

function saveState() {
  fs.writeFileSync(`${stateFile}.new`, JSON.stringify(state), { mode: 0o600 });
  fs.renameSync(`${stateFile}.new`, stateFile);
}

function backend(action, root, extra = []) {
  return new Promise((resolve, reject) => {
    execFile(python, ['-m', 'scpy_installer.desktop_backend', action, root, ...extra],
      { env: process.env, timeout: 240000, maxBuffer: 4 * 1024 * 1024 }, (error, stdout) => {
        try {
          const message = JSON.parse(stdout);
          if (message.ok && !error) return resolve(message.result);
          if (!message.ok && typeof message.error === 'string') return reject(new Error(message.error));
        } catch {}
        reject(new Error('Workspace operation failed. Open Manage software or consult logs/jupyter.log.'));
      });
  });
}

function showHome() {
  navigation++;
  if (active) win.contentView.removeChildView(active.view);
  active = undefined;
  win.setTitle('SpectroChemPy Assistant — Home');
  win.webContents.send('scpy:home');
}

function showLab(lab) {
  if (active !== lab) {
    if (active) win.contentView.removeChildView(active.view);
    win.contentView.addChildView(lab.view);
    active = lab;
  }
  const [width, height] = win.getContentSize();
  lab.view.setBounds({ x: 0, y: 0, width, height });
  win.setTitle('SpectroChemPy Assistant — Study');
  lab.view.webContents.focus();
}

function rootRequired() {
  if (!state.root) throw new Error('Choose an installed workspace first.');
  return state.root;
}

async function manageSoftware() {
  const root = rootRequired();
  if (managers.has(root)) return 'The software manager is already open for this workspace.';
  const log = fs.openSync(path.join(app.getPath('userData'), 'software-manager.log'), 'a', 0o600);
  let child;
  try {
    child = spawn(python, ['-m', 'scpy_installer.desktop_backend', 'manage', root], { env: process.env, stdio: ['ignore', 'pipe', log] });
  } finally { fs.closeSync(log); }
  managers.set(root, child);
  let confirmed = false;
  const ready = new Promise((resolve, reject) => {
    let output = '';
    child.stdout.on('data', chunk => {
      output += chunk.toString();
      const lines = output.split('\n');
      output = lines.pop().slice(-65536);
      for (const line of lines) {
        try {
          const value = JSON.parse(line);
          if (value.event === 'ready') { confirmed = true; resolve(); }
        } catch {}
      }
    });
    child.once('error', () => { managers.delete(root); reject(new Error('The software manager could not start. See software-manager.log in the Desktop profile.')); });
    child.once('exit', code => {
      managers.delete(root);
      if (!confirmed) reject(new Error('The software manager did not open. See software-manager.log in the Desktop profile.'));
      else if (code !== 0 && !win.isDestroyed()) dialog.showErrorBox('Software manager', 'The software manager stopped unexpectedly. Your study remains open; see software-manager.log.');
      if (!win.isDestroyed()) win.webContents.send('scpy:home');
    });
  });
  await withTimeout(ready, 45000, 'The software manager has not confirmed opening. Check its window or software-manager.log before retrying.');
  return 'Software manager opened for this workspace. Installed versions refresh when it closes.';
}

async function openStudy(name) {
  const requestedNavigation = navigation;
  if (typeof name !== 'string' || !name || name.length > 255 || /[/\\\0]/.test(name) || name === '..') throw new Error('Choose a study from the list.');
  const root = rootRequired();
  if (managers.has(root)) throw new Error('Close Manage software before starting or opening a study.');
  const extra = ['--study', name];
  if (Number.isInteger(state.ports[root])) extra.push('--port', String(state.ports[root]));
  const connection = await backend('open', root, extra);
  const url = new URL(connection.url);
  if (url.protocol !== 'http:' || url.hostname !== '127.0.0.1' || url.pathname !== '/lab' || url.username || url.password) throw new Error('Invalid local connection.');
  state.ports[root] = connection.port;
  state.lastStudies[root] = name;
  saveState();
  let lab = sessions.get(root);
  const restoreChats = !lab ? state.chatDocuments[root] : null;
  const navigationURL = new URL(connection.url);
  const recovery = state.recoveries[root];
  if (typeof recovery === 'string' && /^[A-Za-z0-9_-]{32}$/.test(recovery)) navigationURL.searchParams.set('scpy-restart', recovery);
  if (!lab) {
    const { LabView } = require(path.join(upstream, 'build/out/main/labview/labview.js'));
    const { SessionConfig } = require(path.join(upstream, 'build/out/main/config/sessionconfig.js'));
    const partition = 'persist:scpy-' + crypto.createHash('sha256').update(root).digest('hex').slice(0, 24);
    const config = SessionConfig.createRemote(navigationURL.href, true, partition);
    config.workingDirectory = path.join(root, 'workspace');
    sessionConfigs.set(root, config);
    lab = new LabView({ parent: { window: win }, sessionConfig: config, isDarkTheme: false });
    sessions.set(root, lab);
    failedLoads.add(root);
  }
  if (failedLoads.has(root)) {
    const config = sessionConfigs.get(root);
    config.url = navigationURL;
    config.token = url.searchParams.get('token');
    try {
      await loadLab(lab);
      failedLoads.delete(root);
    } catch (error) {
      showHome();
      throw error;
    }
  }
  const notebook = JSON.stringify(connection.notebook);
  const request = JSON.stringify(crypto.randomUUID());
  const deadline = Date.now() + 120000;
  const readinessError = 'JupyterLab did not finish opening the notebook. Retry the study or open Manage software; the workspace was left running.';
  if (navigation === requestedNavigation) showLab(lab);
  while (Date.now() < deadline) {
    try {
      const opened = await withTimeout(lab.view.webContents.executeJavaScript(`(async () => {
      window.scpyDesktopOpenRequest = ${request};
      const lab = window.jupyterapp || window.jupyterlab;
      if (lab) {
        await lab.restored;
        if (window.scpyDesktopOpenRequest !== ${request} || Date.now() > ${deadline}) return false;
        if (lab.commands.hasCommand?.('scpy-assistant:ready')) await lab.commands.execute('scpy-assistant:ready');
        if (window.scpyDesktopOpenRequest !== ${request} || Date.now() > ${deadline}) return false;
        lab.shell.mode = 'multiple-document';
        const savedChats = ${JSON.stringify(restoreChats || {})};
        for (const path of savedChats.paths || []) {
          if (typeof path !== 'string') continue;
          const parts = path.split('/');
          if (parts.length !== 3 || parts[0] !== 'studies' || parts.some(part=>!part || part==='.' || part==='..') || !path.endsWith('.chat')) continue;
          const widget = await lab.commands.execute('docmanager:open', {path, activate:false});
          if (widget?.context) await widget.context.ready;
          if (window.scpyDesktopOpenRequest !== ${request} || Date.now() > ${deadline}) return false;
          if (widget) { widget.addClass('scpy-study-chat'); lab.shell.add(widget, 'right', {rank:600}); widget.fit(); }
        }
        const widget = await lab.commands.execute('docmanager:open', {path: ${notebook}});
        if (widget?.context) await widget.context.ready;
        if (window.scpyDesktopOpenRequest !== ${request} || Date.now() > ${deadline}) return false;
        lab.shell.activateById('scpy-assistant-panel');
        if (savedChats.rightPanel) {
          const matching = [...lab.shell.widgets('right')].find(widget => savedChats.rightPanel.path ? widget.context?.path === savedChats.rightPanel.path : widget.id === savedChats.rightPanel.id);
          if (matching) lab.shell.activateById(matching.id);
        } else if (savedChats.collapsed === true) lab.shell.collapseRight();
        return true;
      }
      return false;
      })()`), Math.max(1, deadline - Date.now()), readinessError);
      if (opened) {
        return '';
      }
    } catch {}
    await new Promise(resolve => setTimeout(resolve, 200));
  }
  lab.view.webContents.executeJavaScript(`if (window.scpyDesktopOpenRequest === ${request}) window.scpyDesktopOpenRequest = null; 0;`).catch(() => {});
  if (navigation === requestedNavigation) showHome();
  throw new Error(readinessError);
}

async function stopRoots(roots) {
  if (!roots.length) return false;
  const choice = await dialog.showMessageBox(win, {
    type: 'question', title: 'Stop workspace',
    message: 'Save and safely stop these workspaces?',
    detail: roots.join('\n') + '\n\nAll connected Lab pages participate. Busy computations or replies block stopping. Original data are preserved.',
    buttons: ['Save and continue', 'I have saved - continue', 'Cancel'], defaultId: 2, cancelId: 2
  });
  if (choice.response === 2) return false;
  for (const root of roots) {
    const lab = sessions.get(root);
    let chatDocuments = state.chatDocuments[root];
    if (lab && !failedLoads.has(root)) {
      const saved = await withTimeout(lab.view.webContents.executeJavaScript(`(() => {
        const lab = window.jupyterapp || window.jupyterlab;
        if (!lab) return null;
        const visible = [...lab.shell.widgets('right')].find(widget => widget.isVisible);
        return {rightPanel:visible ? {id:visible.id,path:visible.context?.path} : null,collapsed:lab.shell.rightCollapsed,paths:['main','right'].flatMap(area=>[...lab.shell.widgets(area)]).filter(widget=>widget.hasClass('scpy-study-chat')).map(widget=>widget.context?.path).filter(path=>typeof path==='string'),activeStudy:lab.shell.currentWidget?.context?.path?.split('/').slice(0,2)};
      })()`), 15000, 'Chat tabs could not be recorded. Desktop remains open.');
      if (saved) chatDocuments = saved;
    }
    await backend('stop', root, ['--mode', choice.response === 0 ? 'save' : 'manual']);
    if (lab) {
      if (chatDocuments) {
        state.chatDocuments[root] = chatDocuments;
        if (chatDocuments.activeStudy?.[0] === 'studies' && /^[A-Za-z0-9_-]+$/.test(chatDocuments.activeStudy[1] || '')) state.lastStudies[root] = chatDocuments.activeStudy[1];
      }
      state.recoveries[root] = checkpointFromURL(lab.view.webContents.getURL(), state.ports[root]);
      saveState();
      await lab.view.webContents.session.cookies.flushStore();
      await lab.view.webContents.session.flushStorageData();
    }
  }
  showHome();
  return true;
}

function register(channel, handler) {
  ipcMain.handle(channel, async (event, ...args) => {
    if (event.sender !== win.webContents || event.senderFrame !== win.webContents.mainFrame || event.senderFrame.url !== homeURL) throw new Error('Untrusted desktop action.');
    if (busy) throw new Error('Wait for the current operation to finish.');
    busy = true;
    try { return await handler(...args); } finally { busy = false; }
  });
}

app.whenReady().then(async () => {
  if (!primaryInstance) return;
  const { userSettings, SettingType, UIMode } = require(path.join(upstream, 'build/out/main/config/settings.js'));
  userSettings.setValue(SettingType.uiMode, UIMode.ManagedByWebApp);
  userSettings.setValue(SettingType.uiModeForSingleFileOpen, UIMode.MultiDocument);
  win = new BrowserWindow({ width: 1120, height: 820, minWidth: 720, minHeight: 600,
    webPreferences: { preload: path.join(__dirname, 'preload.cjs'), nodeIntegration: false, contextIsolation: true, sandbox: true } });
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  win.webContents.on('will-navigate', (event, url) => { if (url !== homeURL) event.preventDefault(); });
  win.on('resize', () => { if (active) showLab(active); });
  win.on('close', event => {
    if (allowClose) return;
    if (busy) { event.preventDefault(); return; }
    if (!sessions.size) return;
    event.preventDefault();
    busy = true;
    stopRoots([...sessions.keys()]).then(stopped => {
      if (stopped) { allowClose = true; win.close(); }
    }).catch(() => dialog.showErrorBox('Desktop remains open', 'Safe stop was not confirmed. Resolve unsaved work or an active computation in the study, then retry.')).finally(() => { busy = false; });
  });
  register('scpy:status', async () => state.root ? { ...await backend('status', state.root), hasStudy: sessions.has(state.root) || Boolean(state.lastStudies[state.root]) } : {});
  register('scpy:choose-workspace', async () => {
    const result = await dialog.showOpenDialog(win, { title: 'Choose an installed workspace', properties: ['openDirectory'] });
    if (!result.canceled) {
      const status = await backend('status', result.filePaths[0]);
      state.root = status.root;
      saveState();
    }
  });
  register('scpy:open-study', openStudy);
  const resumeStudy = async () => {
    if (failedLoads.has(state.root)) throw new Error('The study did not finish loading. Select its study card to retry.');
    const lab = sessions.get(state.root);
    if (lab && !lab.view.webContents.getURL().includes('/scpy-installer-save/restarting')) showLab(lab);
    else if (state.lastStudies[state.root]) return openStudy(state.lastStudies[state.root]);
  };
  register('scpy:resume-study', resumeStudy);
  register('scpy:create-study', title => {
    if (typeof title !== 'string' || !title.trim() || title.length > 160) throw new Error('Enter a short study title.');
    const root = rootRequired();
    if (managers.has(root)) throw new Error('Close Manage software before creating a study.');
    return backend('create', root, ['--title', title]);
  });
  register('scpy:manage-software', manageSoftware);
  register('scpy:stop-workspace', async () => await stopRoots([rootRequired()]) ? 'Workspace stopped safely. Home remains available.' : 'Stop cancelled.');
  const invoke = operation => {
    if (busy) return;
    busy = true;
    return Promise.resolve().then(operation).catch(() => dialog.showErrorBox('Desktop operation', 'The operation failed. Return Home and refresh the workspace.')).finally(() => { busy = false; });
  };
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    { label: 'Assistant', submenu: [
      { label: 'Home', accelerator: 'Alt+H', click: showHome },
      { label: 'Resume study', accelerator: 'Alt+S', click: () => invoke(resumeStudy) },
      { label: 'Manage software…', click: () => invoke(manageSoftware) },
      { type: 'separator' }, { label: 'Quit', accelerator: 'CmdOrCtrl+Q', click: () => win.close() }
    ] }, { role: 'editMenu' }, { role: 'viewMenu' }
  ]));
  await win.loadFile(path.join(__dirname, 'home.html'));
});

app.on('window-all-closed', () => app.quit());
app.on('second-instance', () => { if (win && !win.isDestroyed()) { if (win.isMinimized()) win.restore(); win.focus(); } });
app.on('before-quit', event => { if (!allowClose && (busy || sessions.size) && win && !win.isDestroyed()) { event.preventDefault(); win.close(); } });
