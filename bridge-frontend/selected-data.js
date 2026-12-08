// Work on the live shared notebook, retaining unsaved content and native undo.
export function appendSelectedData(widget, plan, option, current) {
  const context = widget?.context;
  const model = context?.model;
  if (!current() || widget.isDisposed || context.path !== plan.notebook) throw new Error('The selected study changed. Choose the data again.');
  if (!model || model.readOnly || context.contentsModel?.writable === false || !model.sharedModel?.insertCells) {
    throw new Error('The study notebook is not writable. Its cells were not changed.');
  }
  if (!plan.options.includes(option)) throw new Error('Choose a reading option first.');
  const shared = model.sharedModel;
  const index = shared.cells.length;
  shared.transact(() => shared.insertCells(index, [
    {cell_type:'markdown', source:plan.markdown, metadata:{}},
    {cell_type:'code', source:option.code, metadata:{}, execution_count:null, outputs:[]}
  ]));
  widget.content.activeCellIndex = index + 1;
}
