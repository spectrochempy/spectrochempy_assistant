import {locateCell} from './workflow-cells.js';

// Capture a specific editor, cell and source. An intervening edit must win,
// including one made while the server is archiving the two versions.
export function variantTarget(widget,study,block,key,id,current) {
  const notebook=widget.content;
  const model=notebook.model;
  const index=locateCell(notebook,id);
  const cell=index>=0 && model.cells.get(index);
  const before=cell?.sharedModel?.getSource();
  const check=()=>{
    if (!current() || !study.study_id || widget.isDisposed || widget.context.path!==study.notebook ||
        notebook.model!==model || model.readOnly || widget.context.contentsModel?.writable===false ||
        !block.cell_links?.[key]?.includes(id) || block.target!==key || locateCell(notebook,id)!==index ||
        cell?.type!=='code' || model.cells.get(index)!==cell || cell.getMetadata?.('editable')===false ||
        cell.executionState==='running' || !before?.trim() || cell.sharedModel.getSource()!==before) {
      throw new Error('Cannot edit this cell. Check the notebook, permissions and current step.');
    }
  };
  check();
  return {before,index,async apply(proposal,archive) {
    check();
    if (!proposal.trim() || proposal===before) throw new Error('Change the code first.');
    await archive({before,proposal});
    try { check(); }
    catch { throw new Error('Proposal archived. The notebook changed, so the variant was not applied.'); }
    cell.sharedModel.setSource(proposal);
    notebook.activeCellIndex=index;
  }};
}

export function previousSources(versions,current) {
  const choices=new Map();
  for (const {before,proposal,saved} of [...versions].reverse()) {
    for (const [kind,source] of [['Previous',before],['Proposed',proposal]]) {
      if (source!==current && !choices.has(source)) choices.set(source,kind+' · '+new Date(saved).toLocaleString());
    }
  }
  return choices;
}
