import { Dialog, showDialog } from '@jupyterlab/apputils';
import { bindNotebook, coordinateNotebookSaves, readNotebook } from '../editor-adapters/jupyterlab/live-notebook.cjs';
import { notebookActions, notebookRequest, operations } from '../editor-adapters/jupyterlab/notebook-actions.cjs';
import { notebookRelayUrl } from './notebook-relay-url.js';

export function registerAgentNotebook(app, settings, palette) {
  const local = ['127.0.0.1', 'localhost', '[::1]'].includes(window.location.hostname);
  if (!local || navigator.userAgent.includes('SpectroChemPyAssistantDesktop/')) return;
  const initialIds = new WeakMap();
  const shared = new WeakMap();
  const invalidated = new WeakSet();
  const close = panel => {
    shared.get(panel)?.close();
    shared.delete(panel);
  };
  // Lab's Context retains its contents version but strips additional response keys.
  const loads = new Map();
  const issued = model => model?.last_modified && JSON.stringify([model.path, model.last_modified, model.hash ?? null]);
  const contents = app.serviceManager.contents;
  const get = contents.get.bind(contents);
  contents.get = async (...args) => {
    const model = await get(...args);
    const key = issued(model);
    if (model.type === 'notebook' && model.content != null) {
      const identity = model.scpy_study_id ?? null;
      if (key) {
        if (loads.has(key)) {
          if (loads.get(key) !== identity) loads.set(key, null);
        } else if (loads.size < 4096) {
          loads.set(key, identity);
        }
      }
      // Revert reuses the panel. Disarm it before foreign content can reach its model.
      for (const panel of app.shell.widgets('main')) {
        const original = initialIds.get(panel)?.identity;
        if (panel.context?.path === model.path && original && identity !== original) {
          invalidated.add(panel);
          close(panel);
        }
      }
    }
    return model;
  };
  const isNotebook = panel => !!panel?.content?.model?.cells && /^studies\/[^/]+\/[^/]+\.ipynb$/.test(panel.context?.path);
  const remember = panel => {
    if (!isNotebook(panel)) return;
    if (!initialIds.has(panel)) {
      const original = {};
      original.ready = panel.context.ready.then(
        () => (original.identity = loads.get(issued(panel.context.contentsModel)) ?? null),
        () => null,
      );
      initialIds.set(panel, original);
    }
    return initialIds.get(panel).ready;
  };
  const rememberOpenNotebooks = () => {
    for (const panel of app.shell.widgets('main')) remember(panel);
  };
  app.shell.layoutModified?.connect(rememberOpenNotebooks);
  rememberOpenNotebooks();
  app.commands.addCommand('scpy-assistant:unshare-agent-notebook', {
    label: 'Stop sharing this notebook with the local agent',
    isEnabled: () => shared.has(app.shell.currentWidget),
    execute: () => close(app.shell.currentWidget),
  });
  app.commands.addCommand('scpy-assistant:share-agent-notebook', {
    label: 'Share this study notebook with the local agent',
    isEnabled: () => isNotebook(app.shell.currentWidget) && !shared.has(app.shell.currentWidget),
    execute: async () => {
      const panel = app.shell.currentWidget;
      if (!isNotebook(panel) || shared.has(panel)) return;
      const initialId = await remember(panel);
      if (panel.isDisposed || app.shell.currentWidget !== panel || shared.has(panel)) return;
      const path = panel.context.path;
      if (!initialId || invalidated.has(panel)) throw new Error('The original study could not be verified. Save your work and reopen the notebook to share it.');
      const socket = new WebSocket(notebookRelayUrl(window.location, settings.baseUrl, path));
      const confirmations = new Map();
      let identity;
      shared.set(panel, socket);
      const notify = () => {
        app.commands.notifyCommandChanged('scpy-assistant:share-agent-notebook');
        app.commands.notifyCommandChanged('scpy-assistant:unshare-agent-notebook');
      };
      const dispose = () => socket.close();
      panel.disposed.connect(dispose);
      panel.context.pathChanged.connect(dispose);
      socket.onclose = () => {
        panel.disposed.disconnect(dispose);
        panel.context.pathChanged.disconnect(dispose);
        if (shared.get(panel) === socket) shared.delete(panel);
        for (const complete of confirmations.values()) complete(false);
        notify();
      };
      notify();
      await new Promise((resolve, reject) => {
        const finish = event => {
          if (!identity) reject(new Error(event.reason || 'Enable MCP for the project and reopen local JupyterLab.'));
        };
        socket.addEventListener('close', finish, {once:true});
        socket.onmessage = async event => {
          const message = JSON.parse(event.data);
          if (invalidated.has(panel)) return;
          if (!identity) {
            if (panel.isDisposed || panel.context.path !== path || app.shell.currentWidget !== panel ||
                message.study_id !== initialId || !bindNotebook(panel, message.study_id, true, initialId, coordinateNotebookSaves)) {
              socket.close();
              return;
            }
            identity = message.study_id;
            resolve();
            return;
          }
          if (typeof message.allow === 'boolean') {
            confirmations.get(message.id)?.(message.allow);
            return;
          }
          const { id, request } = message;
          const send = result => {
            if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({id, result}));
          };
          const run = (offset, detail, operation) => readNotebook(window.location.origin, path, offset, detail, identity, operation, app, panel);
          const authorize = async () => {
            if (shared.get(panel) !== socket || socket.readyState !== WebSocket.OPEN) return false;
            const allowed = await new Promise(resolve => {
              const timer = setTimeout(() => resolve(false), 5000);
              confirmations.set(id, allow => {clearTimeout(timer); resolve(allow);});
              socket.send(JSON.stringify({id, authorize:true}));
            });
            confirmations.delete(id);
            return allowed && shared.get(panel) === socket && socket.readyState === WebSocket.OPEN;
          };
          try {
            if (panel.isDisposed || panel.context.path !== path) return send({status:'notebook_closed'});
            const {action} = request;
            const validIndex = value => Number.isInteger(value) && value >= 0 && value < 1_000_000_000;
            if (action === 'read_open_notebook') {
              if (!validIndex(request.offset)) throw new Error('Invalid cell offset.');
              return send(run(request.offset));
            }
            if (action === 'read_notebook_cell') {
              const {cell, output, text_offset: textOffset} = request;
              if (!validIndex(cell) || !validIndex(textOffset) || (output != null && !validIndex(output))) throw new Error('Invalid notebook offset.');
              return send(run(0, {cell, output, textOffset}));
            }
            if (!Object.hasOwn(operations, action)) throw new Error('Unsupported notebook operation.');
            const args = {...notebookRequest(action, request), studyId:identity};
            if (action === 'save_notebook') args.authorizeSave = authorize;
            const operate = (_app, widget, current, clip, saves) => {
              if (widget !== panel) return {status:'notebook_unbound'};
              return notebookActions(app, widget, action, args, current, clip, saves);
            };
            if (action === 'delete_cell' && args.confirm) {
              args.confirm = false;
              const result = run(0, null, operate);
              if (result.status !== 'confirmation_required') return send(result);
              const choice = await showDialog({
                title: 'Delete notebook cell?',
                body: `An external agent requests deletion of cell ${args.cell_id} in ${path}.`,
                buttons: [Dialog.cancelButton(), Dialog.warnButton({label:'Delete cell'})],
              });
              if (!choice.button.accept || socket.readyState !== WebSocket.OPEN) return send({status:'cancelled'});
              if (!await authorize()) return send({status:'cancelled'});
              args.confirm = true;
            }
            if (['insert_cell', 'update_cell', 'execute_cell'].includes(action) && !await authorize()) {
              return send({status:'cancelled'});
            }
            send(await run(0, null, operate));
          } catch {
            send({status:'invalid_operation'});
          }
        };
      });
    },
  });
  for (const command of ['scpy-assistant:share-agent-notebook', 'scpy-assistant:unshare-agent-notebook']) {
    palette.addItem({command, category:'SpectroChemPy'});
  }
  app.shell.currentChanged?.connect(() => {
    remember(app.shell.currentWidget);
    app.commands.notifyCommandChanged('scpy-assistant:share-agent-notebook');
    app.commands.notifyCommandChanged('scpy-assistant:unshare-agent-notebook');
  });
}
