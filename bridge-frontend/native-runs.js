import {snapshot} from './workflow-preview.js';
import {captureCells} from './run-comparison.js';

// JupyterLab sends a selection together. Bind each request to the actual
// output future, including CodeCell.execute calls made outside the menus.
export function observeRuns(widget, enabled, save, warn) {
  const notebook=widget.content;
  const session=widget.sessionContext;
  let kernel, batch, stopped=false;
  const sent=(sender,{direction,msg})=>{
    if (direction!=='send' || msg.header.msg_type!=='execute_request' ||
        msg.content.silent || msg.content.store_history===false || !enabled()) return;
    const source=msg.content.code;
    const cell=notebook.widgets.find(w=>w.model.id===msg.metadata?.cellId);
    if (!cell || cell.model.type!=='code' || cell.model.sharedModel.getSource()!==source) return;
    const id=cell.model.id;
    const pending=Promise.resolve().then(async()=>{
      const future=cell.outputArea?.future;
      if (future?.msg.header.msg_id!==msg.header.msg_id) return null;
      const reply=await future.done;
      // CodeCell sets executionCount after its own continuation of future.done.
      await new Promise(resolve=>setTimeout(resolve,0));
      if (sender!==session.session?.kernel || reply?.content.status!=='ok' ||
          cell.isDisposed || cell.outputArea.future!==future ||
          cell.model.executionCount!==reply.content.execution_count) return null;
      return captureCells([0],[{id,source}],new Map([[0,cell.model]]))[0];
    }).catch(()=>null);
    if (!batch) {
      const layout=snapshot(notebook);
      batch=[];
      setTimeout(async()=>{
        const group=batch;
        batch=null;
        const cells=await Promise.all(group);
        if (cells.every(Boolean)) {
          try {await save(cells,layout);} catch(error) {warn(error);}
        }
      },0);
    }
    batch.push(pending);
  };
  const connect=()=>{
    kernel?.anyMessage.disconnect(sent);
    kernel=session.session?.kernel;
    if (!stopped) kernel?.anyMessage.connect(sent);
  };
  session.kernelChanged.connect(connect);
  connect();
  return ()=>{
    stopped=true;
    session.kernelChanged.disconnect(connect);
    kernel?.anyMessage.disconnect(sent);
  };
}
