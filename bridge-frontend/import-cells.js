import {linkCell,locateCell} from './workflow-cells.js';

export const importLabels = ['Read data','Inspect dataset','Plot spectra','Save dataset'];

// Keep reference-only guides available for existing studies and guide lookup.
export function hasCellTemplates(guide) {
  return guide.id === 'general-import' && guide.steps?.length === importLabels.length;
}

export function insertWorkflowCell(widget,study,block,key,anchor,plan) {
  const notebook = widget?.content;
  const model = widget?.context?.model;
  const index = locateCell(notebook,anchor);
  if (!model || widget.isDisposed || notebook.model !== model || widget.context.path !== study.notebook ||
      plan.notebook !== study.notebook || plan.study_id !== study.study_id || !study.study_id ||
      index < 0 || notebook.activeCellIndex !== index || block.target !== key ||
      block.cell_links?.[key]?.length >= 32 || !plan.code?.trim()) {
    throw new Error('The notebook or workflow changed. Preview the cell again.');
  }
  if (model.readOnly || widget.context.contentsModel?.writable === false || !model.sharedModel?.insertCell) {
    throw new Error('The study notebook is read-only.');
  }
  const created = model.sharedModel.insertCell(index+1,{
    cell_type:'code',source:plan.code,metadata:{},outputs:[],execution_count:null
  });
  linkCell(block,key,created.id);
  notebook.activeCellIndex = index+1;
  return index+1;
}
