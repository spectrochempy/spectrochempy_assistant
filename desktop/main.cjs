const { showAbout } = require('./about.cjs');
const { activeContext } = require('./active-context.cjs');
const { app, BrowserWindow, dialog, ipcMain, Menu, clipboard, nativeTheme, screen, shell } = require('electron');
const { windowGeometry } = require('./window-geometry.cjs');
const { applicationUpdates } = require('./application-updates.cjs');
const { updateCenter } = require('./update-center.cjs');
const { execFile, spawn } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { pathToFileURL } = require('node:url');
const { agentBridge, agentConfiguration } = require('./agent-bridge.cjs');
const notebookAdapter = app.isPackaged ? './editor-adapters/jupyterlab/' : '../editor-adapters/jupyterlab/';
const { bindNotebook, readNotebook, coordinateNotebookSaves } = require(notebookAdapter + 'live-notebook.cjs');
const {notebookActions, notebookRequest, operations} = require(notebookAdapter + 'notebook-actions.cjs');
const { loadLab, withTimeout } = require('./lifecycle.cjs');
const { installDesktopNavigation } = require('./lab-navigation.cjs');
const { checkpointFromURL, recoveryForOpen } = require('./session-state.cjs');
const { runtime, devSources } = require('./runtime.cjs');
const { resources, resourceView, helpLinks } = require('./resources.cjs');

const {linuxPackage} = require('./package.json');
const appImage = linuxPackage === 'AppImage';
const agentConfigLimit = appImage
  ? 'The AppImage uses temporary paths. Install the .deb or .rpm package to configure an external MCP client.'
  : '';
if (appImage && app.commandLine.hasSwitch('no-sandbox')) {
  dialog.showErrorBox('Cannot start SpectroChemPy Assistant',
    'This AppImage requires the Chromium sandbox. Use the native package where available.');
  app.exit(1);
}
app.setName('SpectroChemPy Assistant');
app.setAppUserModelId('org.spectrochempy.assistant.desktop');
app.setPath('userData', process.env.SCPY_DESKTOP_PROFILE || path.join(app.getPath('appData'), 'spectrochempy-assistant-prototype'));
fs.mkdirSync(app.getPath('userData'), { recursive: true, mode: 0o700 });
const primaryInstance = app.requestSingleInstanceLock();
if (!primaryInstance) app.quit();
app.setAppLogsPath(path.join(app.getPath('userData'), 'logs'));
const profile = app.getPath('userData');
const stateFile = path.join(profile, 'workspace.json');
const homeURL = pathToFileURL(path.join(__dirname, 'home.html')).href;
const controller = runtime(app, process.resourcesPath, __dirname);
const upstream = controller.upstream;
let state = { root: '', ports: {}, lastStudies: {}, recoveries: {} };
try { state = { ...state, ...JSON.parse(fs.readFileSync(stateFile, 'utf8')) }; } catch {}
if (process.env.SCPY_DESKTOP_WORKSPACE) state.root = process.env.SCPY_DESKTOP_WORKSPACE;
if (!state.ports || typeof state.ports !== 'object') state.ports = {};
for (const name of ['lastStudies', 'recentStudies', 'recoveries', 'archivedRecoveries']) {
  if (!state[name] || typeof state[name] !== 'object' || Array.isArray(state[name])) state[name] = {};
}
const themes = new Set(['system', 'light', 'dark']);
nativeTheme.themeSource = themes.has(state.theme) ? state.theme : 'system';
const sessions = new Map();
const sessionConfigs = new Map();
const failedLoads = new Set();
const agentStudies = new Map();
let agentWorkspaceEpoch = 0;
const agentGrants = new Map();
let agentDeletionPending = false;
const agentConnection = agentBridge(profile, dispatchAgent);
let navigation = 0;
let win;
let webResources;
let gallerySetupPage;
let active;
let busy = false;
let allowClose = false;
let installationDestination;
let completeHomeStartup;
const homeStartup = new Promise(resolve => {completeHomeStartup = resolve;});
const updates = updateCenter({
  application:applicationUpdates({version:app.getVersion(),linuxPackage,directory:path.join(app.getPath('userData'),'updates')}),
  preferences:()=>({automatic:state.updatePreferences?.automatic !== false,prereleases:state.updatePreferences?.prereleases ?? app.getVersion().includes('-')}),
  savePreferences:value=>{state.updatePreferences=value;saveState();},
  workspaceCheck:(root,latestOnly)=>settingsBackend(root,latestOnly?'startup':'check-updates',{},undefined,true),
  workspaceInstall:async (selections,expected)=>settingsAction('scientific',{selections,expected,automatic:(await settingsBackend(rootRequired(),'overview',{},undefined,true)).automatic}),
  confirmInstall:async()=>{
    const result=await dialog.showMessageBox(win,{type:'question',title:'Install Assistant update',message:'Open the system installer and quit Assistant?',
      detail:'The installer will ask you to complete the application update. Workspace software, studies and original data are kept. Running workspaces must first confirm saving and safe shutdown.',
      buttons:['Cancel','Continue to installer'],defaultId:0,cancelId:0});
    return result.response===1;
  },
  stopWorkspaces:async()=>{
    const roots=[...new Set([...sessions.keys(),...(state.root ? [state.root] : [])])];
    return !roots.length || await stopRoots(roots);
  },
  revealInstaller:file=>shell.showItemInFolder(file),
  openInstaller:file=>shell.openPath(file),
  quit:()=>{allowClose=true;app.quit();},
});

function saveState() {
  fs.writeFileSync(`${stateFile}.new`, JSON.stringify(state), { mode: 0o600 });
  fs.renameSync(`${stateFile}.new`, stateFile);
}

function backend(action, root, extra = [], input, timeout = 240000) {
  return new Promise((resolve, reject) => {
    const child = execFile(controller.executable, [...controller.prefix, action, root, ...extra],
      { env: process.env, windowsHide: true, timeout, maxBuffer: 4 * 1024 * 1024 }, (error, stdout) => {
        try {
          const message = JSON.parse(stdout);
          if (message.ok && !error) return resolve(message.result);
          if (!message.ok && typeof message.error === 'string') return reject(new Error(message.error));
        } catch {}
        reject(new Error('Workspace operation failed. Open Manage software or consult logs/jupyter.log.'));
      });
    if (input !== undefined) {
      child.stdin.on('error', () => {});
      child.stdin.end(JSON.stringify(input));
    }
  });
}

function showHome(refresh = true, resumeDialog = false) {
  webResources?.close(true, resumeDialog);
  leaveLab();
  win.setTitle('SpectroChemPy Assistant — Home');
  if (refresh) win.webContents.send('scpy:home');
}

function showLab(lab) {
  webResources?.close();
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

function leaveLab() {
  navigation++;
  if (active) win.contentView.removeChildView(active.view);
  active = undefined;
}

function showResource(resource) {
  leaveLab();
  win.setTitle(`SpectroChemPy Assistant — ${resource.title}`);
  webResources.open(resource);
}

function resumeGallerySetup() {
  if (!gallerySetupPage) return false;
  const url = gallerySetupPage;
  gallerySetupPage = undefined;
  showResource({ title: 'Gallery example', url, fromWorkspaceSetup: true });
  return true;
}

function rootRequired() {
  if (!state.root) throw new Error('Choose an installed workspace first.');
  return state.root;
}


function settingsBackend(root, action, values = {}, saveMode, quiet = false) {
  return new Promise((resolve, reject) => {
    const env = {...process.env};
    delete env.SCPY_PREFERENCE_HOME;
    delete env.SCPY_PREFERENCE_SOURCES;
    if (!app.isPackaged && ['preferences','preferences-save'].includes(action) &&
        root === env.SCPY_DESKTOP_WORKSPACE && env.SCPY_DEV_KERNEL_SPEC) {
      // Only the launcher's private kernel can redirect Dev preferences.
      const spec = JSON.parse(fs.readFileSync(env.SCPY_DEV_KERNEL_SPEC, 'utf8'));
      const {SCP_CONFIG_HOME: home, PYTHONPATH: sources} = spec.env;
      if (!path.isAbsolute(home) || !sources.split(path.delimiter).every(source => path.isAbsolute(source))) {
        throw new Error('Check the Dev kernel preferences and source folders.');
      }
      env.SCPY_PREFERENCE_HOME = home;
      env.SCPY_PREFERENCE_SOURCES = sources;
    }
    const log = fs.openSync(path.join(app.getPath('userData'), 'workspace-management.log'), 'a', 0o600);
    let child;
    try { child = spawn(controller.executable, [...controller.prefix, 'settings', root], {env, windowsHide:true, stdio:['pipe','pipe',log]}); }
    finally {fs.closeSync(log);}
    let buffer = '';
    let result;
    child.stdout.on('data', chunk => {
      buffer += chunk.toString();
      const lines = buffer.split('\n'); buffer = lines.pop();
      for (const line of lines) {
        try {
          const item = JSON.parse(line);
          if (item.event === 'progress' && typeof item.text === 'string') {
            if (!quiet && !win.isDestroyed()) win.webContents.send('scpy:progress', item.text.slice(0,16000));
          } else if (typeof item.ok === 'boolean') result = item;
        } catch {}
      }
    });
    child.once('error', () => reject(new Error('Workspace management could not start. Check workspace-management.log in the Desktop profile.')));
    child.once('close', code => {
      if (code === 0 && result?.ok) {
        if (env.SCPY_PREFERENCE_HOME) result.result.devKernel = true;
        resolve(result.result);
      }
      else reject(new Error(result?.error || 'Workspace management failed. See workspace-management.log in the Desktop profile.'));
    });
    child.stdin.on('error', () => {});
    child.stdin.end(JSON.stringify({action,values,save_mode:saveMode}));
  });
}

async function settingsAction(action, values = {}) {
  const allowed = new Set(['overview','preferences','preferences-save','check-updates','automatic','scientific','extension','plugins','restore','install','uninstall','workspace-template']);
  if (!allowed.has(action) || !values || typeof values !== 'object' || Array.isArray(values)) throw new Error('Choose a workspace action.');
  const root = action === 'install' ? installationDestination : rootRequired();
  if (!root) throw new Error('Choose a new or empty workspace folder first.');
  if (action === 'install' && values.use_current_config === true) values = {...values,template_source:rootRequired()};
  let saveMode;
  if (['scientific','extension','plugins','restore'].includes(action)) {
    const running = (await backend('session-state', root)).running;
    const confirmation = await dialog.showMessageBox(win, {type:'question',title:'Apply workspace changes',
      message: action === 'restore' ? 'Restore the selected previous software?' : 'Apply these software changes?',
      detail: root + '\n\nStudies and original data are kept.' + (running ? ' Running Lab pages must confirm saving before software changes. Busy computations or replies block restarting.' : ' JupyterLab is stopped; no save or restart is needed.'),
      buttons:running ? ['Save and continue','I have saved - continue','Cancel'] : ['Apply changes','Cancel'],defaultId:running ? 2 : 1,cancelId:running ? 2 : 1});
    if (running ? ![0,1].includes(confirmation.response) : confirmation.response !== 0) return {cancelled:true,message:'No software changes applied.'};
    if (running) saveMode = confirmation.response === 0 ? 'save' : 'manual';
  }
  if (action === 'uninstall') {
    const answer = await dialog.showMessageBox(win, {type:'warning',title:'Remove workspace software',message:'Remove Python, SpectroChemPy and JupyterLab?',
      detail:root+'\n\nStudy notebooks, data and results in workspace/ are kept. This removes the managed scientific environment.',
      buttons:['Cancel','Remove software'],defaultId:0,cancelId:0});
    if (answer.response !== 1) return {cancelled:true,message:'Software removal cancelled.'};
    if (!await stopRoots([root])) return {cancelled:true,message:'Software removal cancelled.'};
  }
  let mode;
  if (action === 'preferences-save') {
    const {notebookOpen, ...scientific} = values;
    if (notebookOpen !== undefined && !['ask','manual','auto'].includes(notebookOpen))
      throw Error('Choose how to open a notebook.');
    mode = notebookOpen;
    values = scientific;
  }
  const result = await settingsBackend(root, action, values, saveMode);
  if (action === 'preferences' || action === 'preferences-save') {
    const saved = state.notebookOpening?.[root]?.mode || 'ask';
    if (mode && mode !== saved) {
      state.notebookOpening ??= {};
      state.notebookOpening[root] = {mode, generation:crypto.randomUUID()};
      saveState();
    }
    result.notebookOpen = mode || saved;
  }
  if (['scientific','extension','plugins','restore','install','uninstall'].includes(action) || result.changed) updates.invalidate(root);
  if (action === 'install') {
    if (typeof result.root !== 'string' || !path.isAbsolute(result.root)) throw new Error('Workspace installed. Use Choose workspace to select its folder.');
    if (state.root !== result.root) invalidateScopedAgentStudies();
    state.root = result.root; installationDestination = undefined; saveState();
  }
  if (action === 'uninstall') {
    const lab = sessions.get(root);
    if (lab) {if (active === lab) showHome(false); lab.view.webContents.close();}
    sessions.delete(root); sessionConfigs.delete(root); failedLoads.delete(root);
    forgetAgentStudies(root);
  }
  return result;
}

function showSettings(panel) {
  if (busy) return;
  showHome(false);
  win.webContents.send('scpy:settings', ['agents','updates','software','preferences'].includes(panel) ? panel : undefined);
}

async function openStudy(name, {agent = false, requestedNavigation = navigation, expectedStudy} = {}) {
  if (typeof name !== 'string' || !name || name.length > 255 || /[/\\\0]/.test(name) || name === '..') throw new Error('Choose a study from the list.');
  const root = rootRequired();
  if (typeof state.recoveries[root] === 'string' && (!sessions.has(root) || failedLoads.has(root))) {
    const recoveryBackend = agent ? metadataBackend : backend;
    const result = await recoveryForOpen(root, state, recoveryBackend, saveState, async () => {
      if (agent) throw new Error('Open the study in Assistant to confirm draft recovery, then retry from the agent.');
      const choice = await dialog.showMessageBox(win, {type:'warning', title:'Previous draft recovery unavailable',
        message:'The previous unsent-draft recovery file is no longer available.',
        detail:'It may already have been consumed by an earlier application version. Existing files are kept. Continue without restoring that old draft? Its reference will be kept for diagnosis.',
        buttons:['Continue to study','Cancel'],defaultId:1,cancelId:1});
      return choice.response === 0;
    });
    if (result.cancelled) return 'Study opening cancelled. Recovery reference kept.';
  }
  const extra = ['--study', name];
  if (Number.isInteger(state.ports[root])) extra.push('--port', String(state.ports[root]));
  if (!agent && !sessions.has(root) && !win.isDestroyed()) {
    win.webContents.send('scpy:lab-starting');
  }
  const connection = await backend('open', root, extra);
  if (expectedStudy && (connection.study_id !== expectedStudy.study_id || connection.notebook !== expectedStudy.notebook)) {
    throw new Error('The study notebook changed. Reopen the study.');
  }
  const url = new URL(connection.url);
  if (url.protocol !== 'http:' || url.hostname !== '127.0.0.1' || url.pathname !== '/lab' || url.username || url.password) throw new Error('Invalid local connection.');
  state.ports[root] = connection.port;
  state.lastStudies[root] = name;
  saveState();
  let lab = sessions.get(root);
  const navigationURL = new URL(connection.url);
  if (!lab) {
    const { LabView } = require(path.join(upstream, 'build/out/main/labview/labview.js'));
    const { SessionConfig } = require(path.join(upstream, 'build/out/main/config/sessionconfig.js'));
    const partition = 'persist:scpy-' + crypto.createHash('sha256').update(root).digest('hex').slice(0, 24);
    const config = SessionConfig.createRemote(navigationURL.href, true, partition);
    config.workingDirectory = path.join(root, 'workspace');
    sessionConfigs.set(root, config);
    lab = new LabView({ parent: { window: win }, sessionConfig: config, isDarkTheme: false });
    const contents = lab.view.webContents;
    contents.setUserAgent(contents.getUserAgent() + ' SpectroChemPyAssistantDesktop/1');
    installDesktopNavigation(contents, url.origin, destination => {
      if (active !== lab) return;
      if (destination === 'home') showHome(true, true);
      else if (!busy) showSettings('agents');
    });
    sessions.set(root, lab);
    failedLoads.add(root);
  }
  if (failedLoads.has(root)) {
    const config = sessionConfigs.get(root);
    config.url = navigationURL;
    config.token = url.searchParams.get('token');
    try {
      const [inventory] = await Promise.all([
        metadataBackend('agent-studies', root).catch(() => ({studies: []})),
        loadLab(lab)
      ]);
      lab.studyIdentities = new Map(inventory.studies.map(item => [item.notebook, item.study_id]));
      failedLoads.delete(root);
    } catch (error) {
      if (navigation === requestedNavigation) showHome();
      throw error;
    }
  }
  const notebook = JSON.stringify(connection.notebook);
  const initialStudyId = lab.studyIdentities?.get(connection.notebook) ?? null;
  const request = JSON.stringify(crypto.randomUUID());
  const deadline = Date.now() + 120000;
  const readinessError = 'JupyterLab did not finish opening the notebook. Retry the study or open Manage software; the workspace was left running.';
  if (navigation === requestedNavigation) showLab(lab);
  while (Date.now() < deadline) {
    let opened = false;
    try {
      opened = await withTimeout(lab.view.webContents.executeJavaScript(`(async () => {
      window.scpyDesktopOpenRequest = ${request};
      const lab = window.jupyterapp || window.jupyterlab;
      if (lab) {
        await lab.restored;
        if (window.scpyDesktopOpenRequest !== ${request} || Date.now() > ${deadline}) return false;
        if (lab.commands.hasCommand?.('scpy-assistant:ready')) await lab.commands.execute('scpy-assistant:ready');
        if (window.scpyDesktopOpenRequest !== ${request} || Date.now() > ${deadline}) return false;
        lab.shell.mode = 'multiple-document';
          const previousWidgets = new Set(lab.shell.widgets('main'));
          const activate = ${!agent} || ![...previousWidgets].some(open => open.content?.model?.cells);
          const existing = !activate && [...previousWidgets].find(open =>
            open.context?.path === ${notebook} && open.content?.model?.cells && !open.isDisposed);
          const background = 'scpy-installer:open-notebook-background';
          const command = !activate && lab.commands.hasCommand?.(background) ? background : 'docmanager:open';
          const widget = existing || await lab.commands.execute(command, {path: ${notebook}, activate});
          if (!widget?.context) return false;
          await widget.context.ready;
          if (window.scpyDesktopOpenRequest !== ${request} || Date.now() > ${deadline}) return false;
          const verified = (${bindNotebook.toString()})(widget, ${JSON.stringify(connection.study_id ?? null)}, previousWidgets.has(widget), ${JSON.stringify(initialStudyId)}, ${coordinateNotebookSaves.toString()});
          if (${agent} && !verified) return 'unverified-notebook';
        if (window.scpyDesktopOpenRequest !== ${request} || Date.now() > ${deadline}) return false;
        lab.shell.activateById('scpy-assistant-panel');
        if (${!agent && navigation === requestedNavigation} && verified)
          window.scpyDesktopStudyOpened?.(widget, ${JSON.stringify(connection.study_id ?? null)},
            ${JSON.stringify(state.notebookOpening?.[root] ?? {mode:'ask'})});
        return true;
      }
      return false;
      })()`), Math.max(1, deadline - Date.now()), readinessError);
    } catch {}
    if (opened === 'unverified-notebook') {
      throw new Error('The open tab could not be verified for this study. Save any changes, close the tab, then reopen the study from the agent.');
    }
    if (opened) {
      const previous = Array.isArray(state.recentStudies[root]) ? state.recentStudies[root] : [];
      state.recentStudies[root] = [{ name, opened: Date.now() }, ...previous.filter(item => item?.name !== name)].slice(0, 20);
      saveState();
      return '';
    }
    await new Promise(resolve => setTimeout(resolve, 200));
  }
  lab.view.webContents.executeJavaScript(`if (window.scpyDesktopOpenRequest === ${request}) window.scpyDesktopOpenRequest = null; 0;`).catch(() => {});
  if (navigation === requestedNavigation) showHome();
  throw new Error(readinessError);
}

async function stopRoots(roots, refreshHome = true, quitting = false) {
  if (!roots.length) return false;
  const states = await Promise.all(roots.map(async root => [root, await backend('session-state', root)]));
  const running = states.filter(([_root, status]) => status.running).map(([root]) => root);
  if (!running.length) {showHome(refreshHome); return true;}
  const choice = await dialog.showMessageBox(win, quitting ? {
    type: 'question', title: 'Quit Assistant',
    message: 'Save changes before quitting?',
    detail: 'Quitting without saving discards unsaved edits in all Desktop notebooks and files. Earlier saves, including autosaves, stay on disk. Busy kernels and unsaved changes in other browsers still block shutdown.\n\n' + running.join('\n'),
    buttons: ['Save and quit', 'Quit without saving', 'Cancel'], defaultId: 2, cancelId: 2
  } : {
    type: 'question', title: 'Stop workspace',
    message: 'Save and safely stop these workspaces?',
    detail: running.join('\n') + '\n\nAll connected Lab pages participate. Busy computations block stopping. Original data are preserved.',
    buttons: ['Save and continue', 'I have saved - continue', 'Cancel'], defaultId: 2, cancelId: 2
  });
  if (![0, 1].includes(choice.response)) return false;
  for (const root of running) {
    if (!(await backend('session-state', root)).running) continue;
    const lab = sessions.get(root);
    let activeStudy;
    if (lab && !failedLoads.has(root)) {
      try {
        activeStudy = await withTimeout(lab.view.webContents.executeJavaScript(`(() => {
          const app = window.jupyterapp || window.jupyterlab;
          return app?.shell.currentWidget?.context?.path?.split('/').slice(0, 2);
        })()`), 15000, 'The active study could not be recorded. Desktop remains open.');
      } catch (error) {
        if (!(await backend('session-state', root)).running) continue;
        throw error;
      }
    }
    const args = ['--mode', choice.response === 0 ? 'save' : 'manual'];
    if (quitting && choice.response === 1 && lab && !failedLoads.has(root)) {
      const token = crypto.randomUUID();
      const armed = await withTimeout(lab.view.webContents.executeJavaScript(
        `window.scpyDesktopDiscard?.(${JSON.stringify(token)}) === true`),
        5000, 'Could not confirm the Desktop documents to discard.');
      if (!armed) throw Error('Wait for the study to finish loading or saving. An older extension may need a restart with Save and quit first.');
      args.push('--discard-token', token);
    }
    const stopped = await backend('stop', root, args);
    forgetAgentStudies(root);
    if (lab) {
      if (activeStudy?.[0] === 'studies' && /^[A-Za-z0-9_-]+$/.test(activeStudy[1] || '')) {
        state.lastStudies[root] = activeStudy[1];
      }
      if (stopped.had_server !== false) state.recoveries[root] = checkpointFromURL(lab.view.webContents.getURL(), state.ports[root]);
      saveState();
      await lab.view.webContents.session.cookies.flushStore();
      await lab.view.webContents.session.flushStorageData();
    }
  }
  showHome(refreshHome);
  return true;
}

function forgetAgentStudies(root) {
  agentGrants.delete(root);
  for (const [handle, binding] of agentStudies) {
    if (binding.root === root) agentStudies.delete(handle);
  }
}

function metadataBackend(action, root, args, input) {
  return backend(action, root, args, input, 10000);
}

function invalidateScopedAgentStudies() {
  agentWorkspaceEpoch++;
  for (const [handle, binding] of agentStudies) {
    if (binding.scoped) agentStudies.delete(handle);
  }
}

function agentWorkspaceId(root, epoch) {
  return crypto.createHash('sha256').update(JSON.stringify([root, epoch])).digest('hex');
}

function scientificFileVersions(root, folder, notes) {
  const files = ['study.json', 'assistant-context.local.json'];
  if (notes) files.push(path.basename(notes));
  return files.map(file => {
    const info = fs.lstatSync(path.join(root, 'workspace', folder, file), {bigint:true, throwIfNoEntry:false});
    return info ? [info.dev, info.ino, info.size, info.mtimeNs, info.ctimeNs].join(':') : '';
  }).join('|');
}

async function dispatchAgent(request, confirmSaved = true) {
  if (state.agentConnectionEnabled !== true || !win || win.isDestroyed()) throw new Error('Enable external agents in Assistant settings.');
  const {action, study, selector = 'auto', handle, offset, cell, output, text_offset: textOffset} = request || {};
  if (action === 'connect') return {status: 'connected', workspace_selected: Boolean(state.root)};
  if (action === 'get_active_context') {
    const root = state.root;
    const lab = active;
    const generation = navigation;
    if (!root || !lab || sessions.get(root) !== lab) return {status: 'none'};
    if (busy) return {status: 'busy'};
    return activeContext(lab.view.webContents, sessionConfigs.get(root).url.origin,
      () => state.agentConnectionEnabled && !busy && state.root === root && navigation === generation &&
        active === lab && sessions.get(root) === lab,
      (command, args) => metadataBackend(command, root, args));
  }
  if (action === 'list_studies') {
    const root = rootRequired();
    const epoch = agentWorkspaceEpoch;
    const listing = await metadataBackend('agent-studies', root);
    if (state.root !== root || agentWorkspaceEpoch !== epoch || !state.agentConnectionEnabled) throw new Error('The active workspace changed.');
    return {...listing, workspace_id: agentWorkspaceId(root, epoch)};
  }
  if (action === 'bind_study') {
    const root = rootRequired();
    const epoch = agentWorkspaceEpoch;
    if (request.workspace_id !== agentWorkspaceId(root, epoch)) {
      throw new Error('The active workspace changed. List the studies again.');
    }
    const {study_id: studyId} = request;
    if (typeof studyId !== 'string' || !studyId) throw new Error('Provide an exact study ID.');
    const {studies} = await metadataBackend('agent-studies', root);
    const matches = studies.filter(item => item.study_id === studyId);
    if (matches.length !== 1) throw new Error('Choose one exact study ID from list_studies.');
    const item = matches[0];
    const folder = 'studies/' + item.name;
    const target = await metadataBackend('agent-study', root, ['--study', folder, '--study-id', studyId]);
    if (state.root !== root || agentWorkspaceEpoch !== epoch || !state.agentConnectionEnabled || target.notebook !== item.notebook) {
      throw new Error('The active workspace or study changed. Connect again.');
    }
    const previous = [...agentStudies].find(([, binding]) => binding.scoped && binding.root === root &&
      binding.studyId === studyId && binding.folder === folder && binding.notebook === target.notebook &&
      binding.notes === target.notes);
    const studyHandle = previous?.[0] ?? crypto.randomUUID();
    if (!previous) agentStudies.set(studyHandle, {root, folder, studyId, notebook: target.notebook,
      notes: target.notes, scoped: true});
    return {...target, title: item.title, study_handle: studyHandle};
  }
  if (action === 'get_workspace_diagnostics') {
    const root = rootRequired();
    const diagnostics = await metadataBackend('agent-diagnostics', root);
    if (state.root !== root || state.agentConnectionEnabled !== true) throw new Error('The active workspace changed. Retry the diagnosis.');
    return {...diagnostics, capabilities: {edit_notebook: agentGrants.get(root)?.edit === true,
      execute_notebook: agentGrants.get(root)?.execute === true}};
  }
  if (action === 'propose_workspace_change') {
    const root = rootRequired();
    const {section, suggestion} = request;
    if (!['software', 'preferences', 'agents'].includes(section) ||
        typeof suggestion !== 'string' || !suggestion.trim() || suggestion.length > 2000) {
      throw new Error('Choose a supported settings section and provide a short proposal.');
    }
    if (busy) throw new Error('Wait for the current Assistant operation to finish.');
    const answer = await withTimeout(dialog.showMessageBox(win, {
      type: 'question', title: 'External agent proposal',
      message: 'Open Assistant settings to review this suggestion?', detail: suggestion.trim(),
      buttons: ['Open settings', 'Dismiss'], defaultId: 1, cancelId: 1,
    }), 90000, 'The settings proposal expired.');
    if (answer.response !== 0 || state.root !== root || state.agentConnectionEnabled !== true || busy) {
      return {status: 'dismissed'};
    }
    const workspace = fs.realpathSync(root);
    const deadline = Date.now() + 20000;
    const opened = await withTimeout(win.webContents.executeJavaScript(
      `window.openWorkspaceSettings(${JSON.stringify(section)}, ${JSON.stringify(workspace)}, ${deadline})`
    ), 20000, 'Assistant settings did not open in time.');
    if (!opened || state.root !== root || state.agentConnectionEnabled !== true || busy) {
      return {status: 'settings_unavailable'};
    }
    showHome(false);
    return {status: 'settings_opened', section};
  }
  if (action === 'open_study') {
    if (typeof study !== 'string' || !study.trim() || [...study].length > 255) throw new Error('Provide an exact study title or ID.');
    if (!['auto', 'id', 'title'].includes(selector)) throw new Error('Choose an ID or title selector.');
    const root = rootRequired();
    const requestedNavigation = navigation;
    const queueTimeout = 600000;
    const deadline = Date.now() + queueTimeout;
    await withTimeout(homeStartup, queueTimeout, 'Assistant is still reading the workspace. Try again when it is ready.');
    while (busy && Date.now() < deadline) await new Promise(resolve => setTimeout(resolve, 100));
    if (busy) throw new Error('Assistant is busy. Wait for the current operation to finish and retry.');
    if (state.agentConnectionEnabled !== true || win.isDestroyed() || root !== state.root) {
      throw new Error('The Assistant workspace or connection changed. List the studies again.');
    }
    busy = true;
    try {
      const {studies} = await metadataBackend('agent-studies', root);
      const query = study.trim();
      const matches = studies.filter(item => (selector !== 'title' && (item.study_id === query || item.name === query)) ||
        (selector !== 'id' && item.title.toLowerCase() === query.toLowerCase()));
      if (matches.length !== 1) {
        throw new Error(matches.length ? "Several studies match. Use list_studies and open the intended study with selector 'id'." :
          'No study matches. Use list_studies to find the exact title or ID.');
      }
      const item = matches[0];
      const folder = 'studies/' + item.name;
      const context = await metadataBackend('agent-study', root, ['--study', folder, '--study-id', item.study_id]);
      const message = await openStudy(item.name, {agent: true, requestedNavigation, expectedStudy: context});
      const lab = sessions.get(root);
      if (message || !lab) throw new Error(message || 'The study is unavailable. Reopen the study.');
      const current = await metadataBackend('agent-study', root, ['--study', folder, '--study-id', context.study_id]);
      if (current.notebook !== context.notebook) throw new Error('The study notebook changed. Reopen the study.');
      const previous = [...agentStudies].find(([, binding]) => !binding.scoped &&
        binding.root === root && binding.studyId === current.study_id && binding.notebook === current.notebook);
      const studyHandle = previous?.[0] ?? crypto.randomUUID();
      if (!previous) agentStudies.set(studyHandle, {root, folder, studyId: current.study_id, notebook: current.notebook});
      return {study_handle: studyHandle, study: current.study, title: item.title, notebook: current.notebook};
    } finally {
      busy = false;
      if (!active && !win.isDestroyed()) win.webContents.send('scpy:refresh', true);
    }
  }
  const acting = Object.hasOwn(operations, action);
  const runHistory = ['list_notebook_runs', 'read_notebook_run', 'compare_notebook_runs'].includes(action);
  const projectEvidence = action === 'read_study_project';
  if (!acting && !runHistory && !projectEvidence && !['get_study_context', 'read_study_notes', 'propose_study_note', 'propose_study_workflow', 'preview_study_workflow', 'read_open_notebook', 'read_notebook_cell'].includes(action)) {
    throw new Error('Unknown Assistant operation.');
  }
  const binding = agentStudies.get(handle);
  if (!binding) throw new Error('This study handle is unavailable. Use open_study again.');
  const {root, folder, studyId, notebook} = binding;
  const scopeChanged = () => binding.scoped && (root !== state.root || !state.agentConnectionEnabled);
  if (scopeChanged()) throw new Error('The active workspace changed. Bind the study again.');
  if (binding.scoped && !['get_study_context', 'read_study_notes', 'lookup_api', 'read_open_notebook', 'read_notebook_cell'].includes(action)) {
    throw new Error('This study handle only permits scientific reading.');
  }
  const includeProject = action === 'get_study_context' && request.include_project === true;
  if (binding.scoped && includeProject) throw new Error('Use open_study to read Project evidence.');
  if (binding.scoped && action === 'read_notebook_cell' && output != null) {
    throw new Error('This study handle only permits reading cell source.');
  }
  const context = (action = 'agent-study', extra = [], input) => metadataBackend(action, root, ['--study', folder, '--study-id', studyId, ...extra], input);
  const includeLive = action === 'get_study_context' && request.include_live_revision === true;
  if (includeLive && !binding.scoped) throw new Error('Use bind_study for a scoped scientific check.');
  const scopedNotes = request.include_notes_revision === true ? binding.notes : undefined;
  const initialVersions = includeLive ? scientificFileVersions(root, folder, scopedNotes) : null;
  let verified;
  if (runHistory) {
    verified = await context('agent-runs', [], request);
  } else if (projectEvidence) {
    verified = await context('agent-project', [], request);
  } else if (action === 'read_study_notes' || action === 'propose_study_note') {
    const start = offset ?? 0;
    if (!Number.isSafeInteger(start) || start < 0) throw new Error('Choose a non-negative notes offset.');
    verified = await context('agent-notes', ['--offset', String(start)]);
  } else if (action === 'preview_study_workflow' || action === 'propose_study_workflow') {
    const {guides, expected_context_revision: revision} = request;
    if (!Array.isArray(guides) || guides.length > 8 || !Number.isSafeInteger(revision) || revision < 0) {
      throw new Error('Provide the proposed guides and saved context revision.');
    }
    const input = {guides, expected_context_revision: revision};
    verified = await context('agent-workflow-preview', [], input);
  } else {
    const savedContext = action === 'get_study_context';
    const extra = savedContext && request.include_notes_revision === true ? ['--include-notes-revision'] : [];
    if (includeProject) extra.push('--include-project');
    verified = await context(savedContext ? 'agent-context' : 'agent-study', extra);
  }
  if (scopeChanged() || agentStudies.get(handle) !== binding || verified.notebook !== notebook) throw new Error('The study notebook changed. Reopen the study.');
  if (includeLive) {
    if (request.include_notes_revision === true && scopedNotes !== verified.notes) {
      throw new Error('The study notes changed location. Bind the study again.');
    }
    // The coordinated check validates saved files locally after the final renderer read.
    const liveContext = await dispatchAgent({action:'read_open_notebook', handle, offset:0}, false);
    const changed = initialVersions !== scientificFileVersions(root, folder, scopedNotes);
    if (scopeChanged() || agentStudies.get(handle) !== binding) throw new Error('The active workspace changed.');
    return {...verified, study_handle:handle, scope_changed:changed,
      live_status:liveContext.status, live_revision:liveContext.revision};
  }
  if (runHistory || projectEvidence || ['get_study_context', 'read_study_notes', 'preview_study_workflow'].includes(action)) return {...verified, study_handle: handle};
  if (action === 'propose_study_workflow') {
    if (verified.status === 'revision_conflict') return {...verified, study_handle:handle};
    const contents = sessions.get(root)?.view.webContents;
    const available = () => !busy && root === state.root && state.agentConnectionEnabled === true &&
      agentStudies.get(handle) === binding && contents && !contents.isDestroyed() &&
      sessions.get(root)?.view.webContents === contents;
    if (!available() || verified.status !== 'preview' || verified.study_id !== studyId || verified.study !== folder) {
      throw new Error('Open the study in the active Desktop workspace and wait until it is ready.');
    }
    const origin = sessionConfigs.get(root).url.origin;
    const panel = args => contents.executeJavaScript(`(async () => {
      const app = window.jupyterapp || window.jupyterlab;
      const command = 'scpy-assistant:review-workflow';
      if (location.origin !== ${JSON.stringify(origin)} || !app?.commands.hasCommand(command))
        throw Error('Open the study with an updated Assistant Desktop panel.');
      return app.commands.execute(command, ${JSON.stringify(args)});
    })()`);
    const review = await withTimeout(panel({preview:verified}), 90000, 'Workflow review expired.');
    if (review.status !== 'approved') return {status:review.status, study_handle:handle};
    // Approval is single use. Recheck the external connection before releasing it.
    if (!available()) throw new Error('The active workspace or agent connection changed.');
    const result = await withTimeout(panel({approval:review.approval}), 15000,
      'Save outcome unknown. Read the study context again.');
    return {...result, study_handle:handle};
  }
  if (action === 'propose_study_note') {
    const {expected_notes_revision: expected, text, reference_kind: kind, reference} = request;
    if (expected !== verified.notes_revision) return {status: 'revision_conflict'};
    if (typeof text !== 'string' || !text.trim() || text.length > 2000 ||
        !['step', 'cell', 'result'].includes(kind) || typeof reference !== 'string' ||
        !reference.trim() || reference.length > 255 || /[\r\n]/.test(reference)) {
      throw new Error('Provide a short note and one step, cell, or result reference.');
    }
    if (busy || root !== state.root) throw new Error('Select this workspace and wait until Assistant is ready.');
    const entry = `### ${new Date().toISOString()} · Agent suggestion\n\n- Reference (${kind}): ${reference.trim()}\n\n${text.trim()}`;
    const choice = await withTimeout(dialog.showMessageBox(win, {
      type: 'question', title: 'Proposed study note',
      message: `Review an agent suggestion for ${folder.split('/').at(-1)}`,
      detail: entry, buttons: ['Copy entry', 'Dismiss'], defaultId: 1, cancelId: 1,
    }), 90000, 'The note proposal expired.');
    if (choice.response !== 0) return {status: 'dismissed'};
    const current = await context('agent-notes');
    if (agentStudies.get(handle) !== binding || root !== state.root ||
        state.agentConnectionEnabled !== true || current.notes_revision !== expected ||
        current.notes !== verified.notes || current.notebook !== notebook) {
      return {status: 'revision_conflict'};
    }
    clipboard.writeText(entry);
    return {status: 'copied_for_review', study_handle: handle};
  }
  const permission = acting ? operations[action] : null;
  if (acting && root !== state.root) throw new Error('Select this workspace in Assistant and open the study again.');
  if (permission && (!agentGrants.get(root)?.[permission] || busy)) {
    throw new Error(busy ? 'Wait for the current Assistant operation to finish.' :
      'This action requires permission in Assistant Settings → External agents.');
  }
  const args = acting ? {...notebookRequest(action, request), studyId} : null;
  if (action === 'delete_cell' && args.confirm === true) {
    if (agentDeletionPending) throw new Error('Respond to the pending notebook deletion first.');
    agentDeletionPending = true;
    const prompt = dialog.showMessageBox(win, {
      type: 'question', title: 'Delete notebook cell?',
      message: 'A connected agent requested a notebook cell deletion.',
      detail: `${notebook}
Cell ID: ${args.cell_id}`,
      buttons: ['Cancel', 'Delete cell'], defaultId: 0, cancelId: 0,
    }).finally(() => {agentDeletionPending = false;});
    const answer = await withTimeout(prompt, 90000, 'Notebook deletion approval expired.');
    if (answer.response !== 1) return {status: 'cancelled', notebook, study: folder, study_handle: handle};
    const latest = await context();
    if (state.root !== root || !agentGrants.get(root)?.edit || busy ||
        agentStudies.get(handle) !== binding || latest.notebook !== notebook) {
      throw new Error('The active workspace, permission or notebook changed. Reread the study before deleting.');
    }
  }
  const validIndex = value => Number.isInteger(value) && value >= 0 && value < 1_000_000_000;
  let detail = null;
  if (action === 'read_notebook_cell') {
    if (!validIndex(cell) || !validIndex(textOffset) || (output != null && !validIndex(output))) {
      throw new Error('Choose non-negative indices and text offsets below one billion.');
    }
    detail = {cell, output, textOffset};
  } else if (!acting && !validIndex(offset)) {
    throw new Error('Choose a non-negative cell offset below one billion.');
  }
  const contents = sessions.get(root)?.view.webContents;
  if (!contents || contents.isDestroyed()) throw new Error('The notebook is unavailable. Reopen the study.');
  const origin = sessionConfigs.get(root).url.origin;
  const operation = acting
    ? `(lab, panel, current, clip, saves) => (${notebookActions.toString()})(lab, panel, ${JSON.stringify(action)}, ${JSON.stringify(args)}, current, clip, saves)`
    : 'null';
  const page = await withTimeout(contents.executeJavaScript(
    `(${readNotebook.toString()})(${JSON.stringify(origin)}, ${JSON.stringify(notebook)}, ${JSON.stringify(acting || detail ? 0 : offset)}, ${JSON.stringify(detail)}, ${JSON.stringify(studyId)}, ${operation})`
  ), acting ? 17000 : 5000, acting ? 'Notebook outcome is unknown. Reread before acting and reuse the same execution attempt ID.' : 'Notebook did not respond');
  if ((confirmSaved && (await context()).notebook !== notebook) || agentStudies.get(handle) !== binding || scopeChanged()) {
    throw new Error('The study notebook changed. Reopen the study.');
  }
  const result = binding.scoped && action === 'read_open_notebook' && Array.isArray(page.cells)
    ? {...page, cells: page.cells.map(({index, type}) => ({index, type}))}
    : page;
  return {...result, study: folder, study_handle: handle, notebook};
}

function register(channel, handler, readOnly = false) {
  ipcMain.handle(channel, async (event, ...args) => {
    if (event.sender !== win.webContents || event.senderFrame !== win.webContents.mainFrame || event.senderFrame.url !== homeURL) throw new Error('Untrusted desktop action.');
    if (typeof readOnly === 'function' ? readOnly(...args) : readOnly) return handler(...args);
    if (busy) throw new Error('Wait for the current operation to finish.');
    busy = true;
    try { return await handler(...args); } finally { busy = false; }
  });
}

app.whenReady().then(async () => {
  if (!primaryInstance) return;
  if (process.platform === 'darwin' && !app.isPackaged && process.env.SCPY_DEV_DOCK_ICON) {
    const icon = require('electron').nativeImage.createFromPath(process.env.SCPY_DEV_DOCK_ICON);
    if (!icon.isEmpty()) app.dock.setIcon(icon);
  }
  const { userSettings, SettingType, UIMode } = require(path.join(upstream, 'build/out/main/config/settings.js'));
  userSettings.setValue(SettingType.uiMode, UIMode.ManagedByWebApp);
  userSettings.setValue(SettingType.uiModeForSingleFileOpen, UIMode.MultiDocument);
  const savedBounds = state.windowBounds;
  const validBounds = savedBounds && ['x', 'y', 'width', 'height'].every(key => Number.isInteger(savedBounds[key])) && savedBounds.width > 0 && savedBounds.height > 0;
  const display = validBounds ? screen.getDisplayMatching(savedBounds) : screen.getPrimaryDisplay();
  win = new BrowserWindow({ ...windowGeometry(display.workArea, savedBounds),
    icon: path.join(__dirname, app.isPackaged ? 'icon.png' : '../src/scpy_installer/assets/scpy.png'),
    webPreferences: { preload: path.join(__dirname, 'preload.cjs'), nodeIntegration: false, contextIsolation: true, sandbox: true } });
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  win.webContents.on('will-navigate', (event, url) => { if (url !== homeURL) event.preventDefault(); });
  webResources = resourceView(win);
  win.on('resize', () => { if (active) showLab(active); else webResources.layout(); });
  win.on('closed', () => webResources.close());
  win.on('close', event => {
    state.windowBounds = win.getNormalBounds();
    saveState();
    if (allowClose) return;
    if (busy) { event.preventDefault(); return; }
    if (!sessions.size) return;
    event.preventDefault();
    busy = true;
    stopRoots([...sessions.keys()], true, true).then(stopped => {
      if (stopped) { allowClose = true; win.close(); }
    }).catch(error => dialog.showErrorBox('Desktop remains open', error.message || 'Safe stop was not confirmed. Resolve unsaved work or an active computation in the study, then retry.')).finally(() => { busy = false; });
  });
  register('scpy:status', async () => {
    const root = state.root;
    const status = root ? await backend('home', root) : {};
    const lastStudy = state.lastStudies[root];
    const recent = state.recentStudies[root];
    const opened = new Map(Array.isArray(recent) ? recent.filter(item => typeof item?.opened === 'number')
      .map(item => [item.name, item.opened]) : []);
    for (const study of status.studies || []) study.opened = opened.get(study.name);
    status.studies?.sort((a, b) => (b.opened || 0) - (a.opened || 0) ||
      Number(b.name === lastStudy) - Number(a.name === lastStudy));
    return { ...status, appVersion: app.getVersion(), isDev: !app.isPackaged,
      workspaceName: status.root && (path.basename(status.root) || status.root), theme: nativeTheme.themeSource, hasStudy: sessions.has(root) || Boolean(lastStudy) };
  }, true);
  register('scpy:inventory', async expected => {
    if (!expected || expected !== state.root) return;
    const result = await backend('status', expected);
    if (expected === state.root) return {versions:result.versions,inventory_error:result.inventory_error};
  }, true);
  register('scpy:theme', theme => {
    if (!themes.has(theme)) throw new Error('Choose a supported theme.');
    state.theme = theme;
    saveState();
    nativeTheme.themeSource = theme;
  });
  register('scpy:examples', () => backend('examples', '.'));
  register('scpy:update-status', check => updates.execute(busy ? 'snapshot' : check === true ? 'check' : check === 'latest' ? 'latest' : 'snapshot',{},state.root || ''),true);
  register('scpy:updates', (action,values) => updates.execute(action,values,state.root || ''));
  const about = () => showAbout(win, {app, dialog, shell});
  register('scpy:resource', key => {
    if (key === 'about') return about();
    if (!Object.hasOwn(resources, key)) throw new Error('Unknown resource.');
    showResource(resources[key]);
  });
  let galleryDraft;
  register('scpy:gallery-index', () => backend('gallery-index', '.', [], undefined, 15000));
  register('scpy:gallery-example', async selection => {
    const root=state.root;
    if (!root) throw new Error('Choose a workspace first.');
    const {source,notebook,title}=await backend('gallery-download','.',[],selection,30000);
    if (root!==state.root) throw new Error('Workspace changed. Select the example again.');
    const id=crypto.randomUUID();
    galleryDraft={id,root,previousRoot:root,source,notebook,catalogue:true};
    return {id,title};
  });
  register('scpy:prepare-gallery-import', async () => {
    const clicked = webResources.captureImport();
    const previousRoot = state.root;
    let workspace = previousRoot ? await backend('status', previousRoot).catch(() => undefined) : undefined;
    if (workspace?.status !== 'ready') {
      const choice = await dialog.showMessageBox(win, {
        type: 'question',
        title: 'Import notebook',
        message: 'A ready workspace is needed to import this notebook.',
        detail: 'Choose an installed workspace or create one to save the example as a study.',
        buttons: ['Choose workspace…', 'Create workspace…', 'Cancel'],
        defaultId: 0,
        cancelId: 2,
      });
      if (choice.response === 1) {
        gallerySetupPage = clicked.page;
        return { action: 'create' };
      }
      if (choice.response !== 0) {
        clicked.restorePage();
        return { action: 'cancelled' };
      }
      workspace = await pickWorkspace();
      if (!workspace) {
        clicked.restorePage();
        return { action: 'cancelled' };
      }
      if (workspace.status !== 'ready') return { action: 'unready' };
    }
    const prepared = await clicked.download();
    const payload = { source: prepared.source, notebook: prepared.notebook };
    await backend('check-gallery-import', '.', [], payload);
    const id = crypto.randomUUID();
    galleryDraft = { id, root: workspace.root, previousRoot, ...payload };
    return { id, title: prepared.title };
  });
  register('scpy:resource-action', (action, draftId) => {
    if (action === 'back-to-assistant') showHome(true, true);
    else if (action === 'back-to-settings' || action === 'home') showHome(false);
    else if (action === 'settings-home') { if (!resumeGallerySetup()) showHome(true, true); }
    else if (action === 'cancel-gallery-draft' && galleryDraft && draftId === galleryDraft.id) {
      if (galleryDraft.catalogue) { galleryDraft=undefined; return; }
      const url = galleryDraft.source;
      galleryDraft = undefined;
      showResource({ title: 'Gallery example', url });
    } else if (action === 'resume-gallery') return resumeGallerySetup();
    else if (['back', 'reload', 'browser'].includes(action)) return webResources.navigate(action);
  }, action => ['back-to-assistant', 'back-to-settings', 'home', 'settings-home', 'resume-gallery'].includes(action));
  register('scpy:pick-study', async () => {
    const requestedNavigation = navigation;
    const root = rootRequired();
    const status = await backend('status', root);
    const studies = await fs.promises.realpath(path.join(root, 'workspace', 'studies')).catch(error => {
      if (error.code === 'ENOENT') return null;
      throw error;
    });
    if (!studies || !status.studies.length) return 'No study folders in this workspace. Create a study first.';
    const selection = await dialog.showOpenDialog(win, {
      title: 'Choose a study from this workspace', defaultPath: studies, properties: ['openDirectory'],
    });
    if (selection.canceled) return;
    const selected = await fs.promises.realpath(selection.filePaths[0]);
    const name = path.basename(selected);
    if (path.dirname(selected) !== studies || !status.studies.some(item => item.name === name)) {
      throw new Error('Choose a study folder from the selected workspace.');
    }
    return openStudy(name, {requestedNavigation});
  });
  async function pickWorkspace() {
    const result = await dialog.showOpenDialog(win, { title: 'Choose an installed workspace', properties: ['openDirectory'] });
    if (!result.canceled) return backend('status', result.filePaths[0]);
  }
  function selectWorkspace(root) {
    const previous = state.root;
    state.root = root;
    try {
      saveState();
    } catch (error) {
      state.root = previous;
      throw error;
    }
    if (root !== previous) invalidateScopedAgentStudies();
  }
  register('scpy:choose-workspace', async () => {
    const workspace = await pickWorkspace();
    if (!workspace) return;
    selectWorkspace(workspace.root);
    return {message:''};
  });
  register('scpy:open-study', name => openStudy(name));
  register('scpy:home-ready', () => {
    completeHomeStartup();
    // Load the Desktop side of JupyterLab after Home is interactive. The
    // normal open path reuses these modules and owns all server lifecycle.
    setImmediate(() => {
      if (!state.root || busy || !win || win.isDestroyed()) return;
      try {
        require(path.join(upstream, 'build/out/main/labview/labview.js'));
        require(path.join(upstream, 'build/out/main/config/sessionconfig.js'));
      } catch { /* Retry and report errors on explicit open. */ }
    });
  }, true);
  register('scpy:agent-status', () => state.agentConnectionEnabled === true, true);
  register('scpy:agent-permissions', () => ({
    available: Boolean(state.agentConnectionEnabled && state.root),
    ...agentGrants.get(state.root),
    configLimit: agentConfigLimit,
  }), true);
  register('scpy:agent-permission', (permission, enabled) => {
    if (!['edit', 'execute'].includes(permission) || typeof enabled !== 'boolean') throw new Error('Invalid permission.');
    if (!state.agentConnectionEnabled || !state.root) throw new Error('Enable external agents and select a workspace first.');
    agentGrants.set(state.root, {...agentGrants.get(state.root), [permission]: enabled});
  }, true);
  register('scpy:agent-config', async client => {
    if (agentConfigLimit) throw new Error(agentConfigLimit);
    const source = path.resolve(__dirname, '../src');
    const configController = app.isPackaged ? controller : {...controller, prefix: ['-c',
      `import sys; sys.path.insert(0, ${JSON.stringify(source)}); from scpy_installer.desktop_backend import main; raise SystemExit(main())`]};
    const launch = app.isPackaged ? [process.execPath] : [controller.executable, path.resolve(__dirname, '../scripts/desktop.py'),
      'start', '--upstream', upstream, '--profile', profile];
    const config = agentConfiguration(client, configController, profile, launch, app.isPackaged);
    await agentConnection.start();
    state.agentConnectionEnabled = true;
    saveState();
    clipboard.writeText(config);
    return 'Configuration copied. Add it to your client’s MCP settings.';
  });
  register('scpy:agent-disable', () => {
    state.agentConnectionEnabled = false;
    saveState();
    invalidateScopedAgentStudies();
    agentStudies.clear();
    agentGrants.clear();
    agentConnection.stop();
    return 'External agent connection disabled.';
  });
  const resumeStudy = async () => {
    if (failedLoads.has(state.root)) throw new Error('The study did not finish loading. Select its study card to retry.');
    const lab = sessions.get(state.root);
    if (lab && !lab.view.webContents.getURL().includes('/scpy-installer-save/restarting')) showLab(lab);
    else if (state.lastStudies[state.root]) return openStudy(state.lastStudies[state.root]);
  };
  register('scpy:resume-study', resumeStudy);
  let studyDataSelection;
  register('scpy:create-study', async (title, demo = false, galleryId, options = {}) => {
    if (typeof title !== 'string' || !title.trim() || title.length > 160) throw new Error('Enter a short study title.');
    if (typeof demo !== 'boolean' && demo !== 'nmr') throw new Error('Choose a supported study type.');
    const draft = galleryId === undefined ? undefined : galleryDraft;
    if (galleryId !== undefined && (!draft || draft.id !== galleryId || draft.previousRoot !== state.root || demo)) {
      throw new Error('Return to the gallery example and prepare the import again.');
    }
    const root = draft?.root || rootRequired();
    if (!options || typeof options !== 'object' || Array.isArray(options)
        || Object.keys(options).some(key => !['language','data_dir','link_data','open_after'].includes(key))) throw new Error('Choose supported study options.');
    const {language = 'en', data_dir: dataDir, link_data: linkData = true, open_after: openAfter = true} = options;
    if (!['en','fr'].includes(language) || typeof linkData !== 'boolean' || typeof openAfter !== 'boolean') throw new Error('Choose supported study options.');
    if (dataDir !== undefined && (typeof dataDir !== 'string' || !studyDataSelection
        || studyDataSelection.root !== root || studyDataSelection.path !== dataDir)) throw new Error('Choose the external measurements folder with Browse.');
    if ((demo || draft) && (language !== 'en' || dataDir !== undefined || !linkData || !openAfter)) throw new Error('Use study options for a new blank study.');
    const requestedNavigation = navigation;
    const created = await backend('create', root, [
      '--title', title, ...(demo ? [demo === 'nmr' ? '--nmr-demo' : '--demo'] : []), ...(draft ? ['--gallery-import'] : []),
      ...(language === 'en' ? [] : ['--language', language]), ...(dataDir === undefined ? [] : ['--data-dir', dataDir]), ...(!linkData ? ['--no-data-link'] : []),
    ], draft && { source: draft.source, notebook: draft.notebook });
    studyDataSelection = undefined;
    if (draft) galleryDraft = undefined;
    if (!openAfter) return { ...created, message: 'Open the new study from Recent studies when ready.' };
    try {
      if (root !== state.root) selectWorkspace(root);
      return { ...created, message: await openStudy(created.study, {requestedNavigation}) };
    } catch (error) {
      return { ...created, openError: error.message };
    }
  });
  register('scpy:dev-sources', expected => expected === state.root ? devSources(app, state.root) : [], true);
  register('scpy:settings', settingsAction);
  register('scpy:copy-connection', async () => {
    const result = await settingsBackend(rootRequired(), 'connection');
    const url = new URL(result.url);
    if (url.protocol !== 'http:' || url.hostname !== '127.0.0.1' || url.pathname !== '/lab') throw new Error('Invalid local connection.');
    clipboard.writeText(url.href);
    return 'Private local connection copied. Keep this link private.';
  });
  register('scpy:pick-folder', async purpose => {
    if (!['workspace','data','study-data','source','plugin'].includes(purpose)) throw new Error('Choose a supported folder.');
    const selected = await dialog.showOpenDialog(win, {title:purpose === 'workspace' ? 'Choose a new or empty workspace folder' : purpose === 'study-data' ? 'Choose external measurements folder' : 'Choose a folder', properties:['openDirectory','createDirectory']});
    if (selected.canceled) return null;
    if (purpose === 'workspace') installationDestination = selected.filePaths[0];
    if (purpose === 'study-data') studyDataSelection = {root: rootRequired(), path: selected.filePaths[0]};
    return selected.filePaths[0];
  });
  register('scpy:pick-plugin', async () => {
    const selected = await dialog.showOpenDialog(win, {title:'Choose a plugin wheel',properties:['openFile'],filters:[{name:'Python wheel',extensions:['whl']}]});
    return selected.canceled ? null : selected.filePaths[0];
  });
  register('scpy:stop-workspace', async () => {
    const root=rootRequired();
    if (!(await backend('session-state',root)).running) return 'JupyterLab is already stopped. The workspace remains selected.';
    return await stopRoots([root],false) ? 'JupyterLab stopped. The workspace remains selected.' : 'Stop cancelled.';
  });
  const invoke = operation => {
    if (busy) return;
    busy = true;
    return Promise.resolve().then(operation).catch(() => dialog.showErrorBox('Desktop operation', 'The operation failed. Return Home and refresh the workspace.')).finally(() => { busy = false; });
  };
  const goHome = () => {
    try {
      if (!resumeGallerySetup()) showHome(true, true);
    } catch {
      dialog.showErrorBox('Desktop operation', 'The operation failed. Return Home and refresh the workspace.');
    }
  };
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    { label: process.platform === 'darwin' ? app.getName() : 'Assistant', submenu: [
      { label: 'Home', accelerator: 'Alt+H', click: goHome },
      { label: 'Resume study', accelerator: 'Alt+S', click: () => invoke(resumeStudy) },
      { label: 'Workspace settings…', click: showSettings },
      { type: 'separator' }, { label: 'Quit', accelerator: 'CmdOrCtrl+Q', click: () => win.close() }
    ] }, { role: 'editMenu' }, { role: 'viewMenu' },
    { role: 'help', submenu: [
      { label: 'About SpectroChemPy Assistant', click: () => invoke(about) },
      { label: 'SpectroChemPy Assistant user guide', click: () => invoke(() => showResource(resources.assistant)) },
      { label: "What's new", click: () => invoke(() => showResource(resources.whatsnew)) },
      { label: 'SpectroChemPy documentation', click: () => invoke(() => showResource(resources.documentation)) },
      { label: 'SpectroChemPy NMR documentation', click: () => invoke(() => showResource(resources.nmr)) },
      { type:'separator' },
      ...helpLinks.map(group => ({label:group.label,submenu:group.links.map(link => ({label:link.label,click:() => invoke(() => showResource(resources[link.id]))}))})),
      { type:'separator' },
      { label: 'GitHub', click: () => invoke(() => showResource(resources.github)) },
      { label: 'Report an issue', click: () => invoke(() => showResource(resources.issues)) },
    ] }
  ]));
  await win.loadFile(path.join(__dirname, 'home.html'));
  if (state.agentConnectionEnabled === true) {
    await agentConnection.start().catch(error => dialog.showErrorBox('External agent connection', error.message));
  }
});

app.on('will-quit', () => agentConnection.stop());
app.on('window-all-closed', () => app.quit());
app.on('second-instance', () => { if (win && !win.isDestroyed()) { if (win.isMinimized()) win.restore(); win.focus(); } });
app.on('before-quit', event => { if (!allowClose && (busy || sessions.size) && win && !win.isDestroyed()) { event.preventDefault(); win.close(); } });
