import { registerAgentNotebook } from "./agent-notebook";
import { assistantPlugin } from './assistant-panel';
import { ICommandPalette } from '@jupyterlab/apputils';
import { ServerConnection } from '@jupyterlab/services';
import { IDocumentManager } from '@jupyterlab/docmanager';
import { ILayoutRestorer } from '@jupyterlab/application';

const plugin = {
  id: 'scpy-installer-save-bridge:plugin',
  autoStart: true,
  requires: [IDocumentManager, ILayoutRestorer, ICommandPalette],
  activate: (app, manager, restorer, palette) => {
    app.commands.addCommand('scpy-installer:open-notebook-background', {
      execute: ({path}) => {
        const parts = typeof path === 'string' ? path.split('/') : [];
        if (parts.length !== 3 || parts[0] !== 'studies' ||
            !parts[1] || ['.', '..'].includes(parts[1]) || /[\\\0]/.test(parts[1]) ||
            !/^[a-zA-Z0-9][a-zA-Z0-9._-]*\.ipynb$/.test(parts[2])) {
          throw new Error('Choose a study notebook.');
        }
        return manager.openOrReveal(path, 'Notebook', undefined, {activate: false});
      },
    });
    const settings = app.serviceManager.serverSettings;
    registerAgentNotebook(app, settings, palette);
    const socketURL = settings.wsUrl.replace(/\/$/, '') + '/scpy-installer-save/ws';
    const restartBase = settings.baseUrl.replace(/\/$/, '') + '/scpy-installer-save';
    app.commands.addCommand('scpy-installer:save-notebook-guarded', {
      execute: async ({path, model, expected, studyId}) => {
        const response = await ServerConnection.makeRequest(restartBase + '/notebook', {
          method: 'POST',
          body: JSON.stringify({path, model, hash: expected.hash, algorithm: expected.hash_algorithm, study_id: studyId}),
        }, settings);
        if (!response.ok) {
          const error = new Error('The guarded notebook save did not complete.');
          error.name = 'ModalCancelError';
          error.scpySaveStatus = response.status === 409 ? 'disk_conflict' : 'save_error';
          throw error;
        }
        return response.json();
      },
    });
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
      for (const widget of ['main', 'left', 'right'].flatMap(area => [...app.shell.widgets(area)])) {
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
    // The native quit dialog grants one request in this renderer only.
    // Other connected Lab pages receive the request without this local grant.
    let ready=false;
    app.restored.then(()=>{ready=true;});
    let grant=null;
    let discard=new Set();
    const clearGrant=()=>{
      if (!grant) return;
      clearTimeout(grant.timer);
      for (const model of grant.models) model.contentChanged.disconnect(clearGrant);
      grant=null;
      discard.clear();
    };
    window.scpyDesktopDiscard=token=>{
      if (job || document.documentElement.dataset.scpyBusy==='true' ||
          !ready || !token || socket?.readyState!==WebSocket.OPEN) return false;
      const models=new Set([...contexts().values()].filter(c=>c.model.dirty).map(c=>c.model));
      clearGrant();
      grant={token,models,timer:setTimeout(clearGrant,30000)};
      for (const model of models) model.contentChanged.connect(clearGrant);
      return true;
    };
    const pendingEdits=()=>[...contexts().values()].some(c=>c.model.dirty && !discard.has(c.model));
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
      clearGrant();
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
      if (value.type === 'hello') {send({type:'hello', protocol:7}); return;}
      if (value.type === 'cancel') { release(); return; }
      if (value.type === 'prepare') {
        job = value.id;
        acknowledged = false;
        const allowed=value.save===false && grant?.token && grant.token===value.discard_token;
        if (allowed) {
          // Consume the token once. Keep listening for edits until navigation,
          // including edits to an already-dirty model during the checkpoint.
          grant.token=null;
          clearTimeout(grant.timer);
          discard=grant.models;
        } else clearGrant();
        freeze(allowed ? 'Closing Desktop without saving…' : value.save ? 'Saving open documents before restarting JupyterLab...' : 'Checking saved documents before restarting JupyterLab...');
        await app.restored;
        await tick();
        await Promise.all([...contexts().values()].map(context => context.ready));
        const documents = [...contexts()].map(([path, context]) => ({path, dirty: context.model.dirty, discard: discard.has(context.model), writable: context.contentsModel?.writable === true}));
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
        if (pendingEdits()) throw new Error('A document still contains unsaved changes');
        if (job !== value.id) return;
        acknowledged = true;
        send({type: 'saved', id: job});
        freeze(discard.size ? 'Quitting without saving…' : 'Documents saved. JupyterLab is restarting; editing is temporarily paused.');
      } else if (value.type === 'detach') {
        if (pendingEdits()) throw new Error('Save your document changes before restarting.');
        await restorer.save(app.shell.saveLayout());
        const url = new URL(window.location.href); url.searchParams.delete('token');
        url.searchParams.delete('scpy-restart');
        const response = await ServerConnection.makeRequest(restartBase+'/checkpoint', {method:'POST', headers:{'Content-Type':'application/json'},
          body:JSON.stringify({ticket:value.id, browser:value.browser, record:{url:url.pathname+url.search+url.hash, inputs:{}}})}, settings);
        const receipt = await response.json();
        if (!response.ok) throw new Error(receipt.message || 'The restart location could not be saved.');
        if (job!==value.id || pendingEdits()) throw new Error('A document changed while closing. Retry.');
        // Avoid a second unload prompt only after the server accepted the checkpoint.
        for (const model of discard) if (!model.isDisposed) model.dirty=false;
        committed = true;
        // A neutral page unloads the old Yjs documents. Keeping the Lab app alive
        // across the restart can merge stale RTC state into the new server.
        window.location.replace(restartBase + '/restarting?checkpoint=' + encodeURIComponent(receipt.checkpoint));
      }
    };
    const connect = () => {
      socket = new WebSocket(socketURL);
      socket.onmessage = event => message(event).catch(error => send({type: 'error', id: job, message: error.message}));
      socket.onclose = event => {
        if (!committed) {
          release();
          reconnect = setTimeout(connect, 2000);
        }
      };
    };
    window.addEventListener('pagehide', () => { clearGrant(); clearTimeout(reconnect); if (socket) socket.close(); });
    connect();
  }
};
export default [plugin, assistantPlugin];
