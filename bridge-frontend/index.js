import { assistantPlugin } from './assistant-panel';
import { IDocumentManager } from '@jupyterlab/docmanager';

const plugin = {
  id: 'scpy-installer-save-bridge:plugin',
  autoStart: true,
  requires: [IDocumentManager],
  activate: (app, manager) => {
    const settings = app.serviceManager.serverSettings;
    const socketURL = settings.wsUrl.replace(/\/$/, '') + '/scpy-installer-save/ws';
    let socket;
    let job = null;
    let overlay = null;
    let previousFocus = null;
    let reconnect;
    let acknowledged = false;
    let committed = false;
    const observed = new Set();
    const contexts = () => {
      const found = new Map();
      for (const widget of app.shell.widgets('main')) {
        const context = manager.contextForWidget(widget);
        if (context && !found.has(context.path)) {
          found.set(context.path, context);
          if (!observed.has(context)) {
            observed.add(context);
            context.model.stateChanged.connect(() => {
              if (job && acknowledged && context.model.dirty) {
                send({type: 'error', id: job, message: 'A document changed after saving; retry before restarting'});
              }
            });
            context.disposed.connect(() => observed.delete(context));
          }
        }
      }
      return found;
    };
    const send = value => {
      if (socket && socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(value));
    };
    const freeze = text => {
      if (!overlay) {
        previousFocus = document.activeElement;
        if (previousFocus && previousFocus.blur) previousFocus.blur();
        overlay = document.createElement('div');
        overlay.setAttribute('role', 'status');
        overlay.tabIndex = 0;
        overlay.style.cssText = 'position:fixed;inset:0;z-index:900;background:rgba(245,247,250,.94);display:flex;align-items:center;justify-content:center;color:#16334b;font:18px sans-serif;padding:32px;text-align:center;';
        document.body.appendChild(overlay);
        overlay.focus();
      }
      overlay.textContent = text;
    };
    const release = () => {
      job = null;
      acknowledged = false;
      committed = false;
      if (overlay) overlay.remove();
      overlay = null;
      if (previousFocus && previousFocus.isConnected && previousFocus.focus) previousFocus.focus();
    };
    document.addEventListener('keydown', event => {
      if (overlay && !(event.target.closest && event.target.closest('.jp-Dialog'))) {
        event.preventDefault();
        event.stopImmediatePropagation();
      }
    }, true);
    const tick = () => new Promise(resolve => setTimeout(resolve, 50));
    const message = async event => {
      const value = JSON.parse(event.data);
      if (value.type === 'hello') return;
      if (value.type === 'cancel') { release(); return; }
      if (value.type === 'prepare') {
        job = value.id;
        acknowledged = false;
        freeze('Saving open documents before restarting JupyterLab...');
        await app.restored;
        await tick();
        await Promise.all([...contexts().values()].map(context => context.ready));
        const documents = [...contexts()].map(([path, context]) => ({path, dirty: context.model.dirty, writable: context.contentsModel?.writable === true}));
        if (job === value.id) send({type: 'plan', id: job, documents});
      } else if (value.type === 'save' && job === value.id) {
        const current = contexts();
        for (const path of value.paths) {
          const context = current.get(path);
          if (!context) throw new Error('An open document changed while saving');
          await context.ready;
          await context.save();
        }
        await tick();
        if ([...contexts().values()].some(context => context.model.dirty)) throw new Error('A document still contains unsaved changes');
        if (job !== value.id) return;
        acknowledged = true;
        send({type: 'saved', id: job});
        freeze('Documents saved. JupyterLab is restarting; editing is temporarily paused.');
      } else if (value.type === 'committed' && job === value.id) {
        committed = true;
        freeze('Documents saved. JupyterLab is restarting...');
      }
    };
    const connect = () => {
      socket = new WebSocket(socketURL);
      socket.onmessage = event => message(event).catch(error => send({type: 'error', id: job, message: error.message}));
      socket.onclose = event => {
        if (event.code === 1013) { job = 'restarting'; committed = true; }
        if (committed) {
          freeze('Documents saved. Waiting for JupyterLab to restart...');
          const poll = async () => {
            try {
              const response = await fetch(settings.baseUrl + 'api/status', {credentials:'same-origin'});
              if (response.ok) { window.location.reload(); return; }
            } catch (_) { }
            reconnect = setTimeout(poll, 1000);
          };
          reconnect = setTimeout(poll, 1000);
        } else {
          release();
          reconnect = setTimeout(connect, 2000);
        }
      };
    };
    window.addEventListener('pagehide', () => { clearTimeout(reconnect); if (socket) socket.close(); });
    connect();
  }
};
export default [plugin, assistantPlugin];
