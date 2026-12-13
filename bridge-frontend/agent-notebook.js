import { Dialog, showDialog } from '@jupyterlab/apputils';
import { bindNotebook, coordinateNotebookSaves, readNotebook } from '../editor-adapters/jupyterlab/live-notebook.cjs';
import { notebookActions, notebookRequest, operations } from '../editor-adapters/jupyterlab/notebook-actions.cjs';

export function registerAgentNotebook(app, settings, palette) {
  const local = ['127.0.0.1', 'localhost', '[::1]'].includes(window.location.hostname);
  if (!local || navigator.userAgent.includes('SpectroChemPyAssistantDesktop/')) return;
  const shared = new WeakMap();
  const isNotebook = panel => !!panel?.content?.model?.cells && /^studies\/[^/]+\/[^/]+\.ipynb$/.test(panel.context?.path);
  const close = panel => {
    shared.get(panel)?.close();
    shared.delete(panel);
  };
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
      await panel.context.ready;
      if (panel.isDisposed || app.shell.currentWidget !== panel || shared.has(panel)) return;
      const path = panel.context.path;
      const url = new URL(settings.wsUrl.replace(/\/$/, '') + '/scpy-assistant/agent-notebook', window.location.href);
      url.searchParams.set('notebook', path);
      const socket = new WebSocket(url);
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
          if (!identity) {
            if (panel.isDisposed || panel.context.path !== path || app.shell.currentWidget !== panel ||
                !message.study_id || !bindNotebook(panel, message.study_id, true, message.study_id, coordinateNotebookSaves)) {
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
              const allowed = await new Promise(resolve => {
                const timer = setTimeout(() => resolve(false), 5000);
                confirmations.set(id, allow => {clearTimeout(timer); resolve(allow);});
                socket.send(JSON.stringify({id, confirmation:true}));
              });
              confirmations.delete(id);
              if (!allowed) return send({status:'cancelled'});
              args.confirm = true;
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
    app.commands.notifyCommandChanged('scpy-assistant:share-agent-notebook');
    app.commands.notifyCommandChanged('scpy-assistant:unshare-agent-notebook');
  });
}
