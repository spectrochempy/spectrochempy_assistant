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
        (block===null ? notebook.activeCell?.model!==cell :
          !block.cell_links?.[key]?.includes(id) || block.target!==key) ||
        locateCell(notebook,id)!==index ||
        cell?.type!=='code' || model.cells.get(index)!==cell || cell.getMetadata?.('editable')===false ||
        cell.executionState==='running' || !before?.trim() || cell.sharedModel.getSource()!==before) {
      throw new Error('Cannot edit this cell. Check the notebook, permissions and current step.');
    }
  };
  check();
  return {before,index,check,async apply(proposal,archive) {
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

// Keep an in-memory reference only. Notebook outputs alone cannot prove
// which source produced them, especially after closing and reopening a file.
export class VariantReferences {
  constructor() {this.sources=new WeakMap();}
  observe(cell) {
    if (cell?.type!=='code') return;
    const source=cell.sharedModel.getSource();
    if (!this.sources.has(cell) || (cell.executionCount && !cell.isDirty && cell.executionState!=='running'))
      this.sources.set(cell,source);
  }
  previous(cell) {
    const source=this.sources.get(cell);
    return source?.trim() && source!==cell.sharedModel.getSource() ? source : null;
  }
}

// Highlight the differing span without building a quadratic diff for long cells.
export function changedSpan(before,after) {
  let start=0,end=0;
  const limit=Math.min(before.length,after.length);
  while (start<limit && before[start]===after[start]) start++;
  while (end<limit-start && before.at(-1-end)===after.at(-1-end)) end++;
  return [before,after].map(s=>[s.slice(0,start),s.slice(start,s.length-end),s.slice(s.length-end)]);
}
