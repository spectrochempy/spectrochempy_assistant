function bindNotebook(widget, studyId, alreadyOpen, initialStudyId = null) {
  if (!studyId) return true;
  const bindings = window.scpyDesktopNotebookStudies ??= new WeakMap();
  const previous = bindings.get(widget);
  if (previous !== undefined ? previous !== studyId : alreadyOpen && initialStudyId !== studyId) return false;
  bindings.set(widget, studyId);
  return true;
}

function readNotebook(origin, path, offset, detail = null, studyId = null) {
  if (window.location.origin !== origin) return {status: 'unavailable'};
  const lab = window.jupyterapp || window.jupyterlab;
  const panels = lab ? [...lab.shell.widgets('main')].filter(widget =>
    widget.context?.path === path && widget.content?.model?.cells && !widget.isDisposed) : [];
  if (!panels.length) return {status: 'notebook_closed', notebook: path};
  const panel = panels.find(widget => window.scpyDesktopNotebookStudies?.get(widget) === studyId);
  if (!panel) return {status: 'notebook_unbound', notebook: path};
  const cells = panel.content.model.cells;
  const clip = (value, limit, start = 0) => {
    const text = Array.isArray(value) ? value.join('') : typeof value === 'string' ? value : '';
    const splitsSurrogatePair = index =>
      text.charCodeAt(index - 1) >= 0xD800 && text.charCodeAt(index - 1) <= 0xDBFF &&
      text.charCodeAt(index) >= 0xDC00 && text.charCodeAt(index) <= 0xDFFF;
    if (splitsSurrogatePair(start)) start--;
    const boundary = start + limit;
    const end = splitsSurrogatePair(boundary) ? boundary - 1 : boundary;
    return {text: text.slice(start, end), truncated: text.length > end,
      next_text_offset: text.length > end ? end : null};
  };
  const outputText = output => output.text ?? output.data?.['text/plain'] ??
    (output.output_type === 'error' ? [output.ename, ': ', output.evalue] : '');
  if (detail) {
    const {cell: index, output: position, textOffset} = detail;
    if (index >= cells.length) return {status: 'cell_missing'};
    const cell = cells.get(index);
    const outputCount = cell.outputs?.length ?? 0;
    const result = {status: 'open', index, id: cell.id, type: cell.type, output_count: outputCount};
    if (position == null) return {...result, ...clip(cell.sharedModel.getSource(), 12000, textOffset)};
    if (position >= outputCount) return {...result, status:'output_missing'};
    const output = cell.outputs.get(position).toJSON();
    return {...result, output: position, output_type: output.output_type, ...clip(outputText(output), 4000, textOffset)};
  }
  const page = [];
  for (let index = offset; index < Math.min(offset + 5, cells.length); index++) {
    const cell = cells.get(index);
    const outputs = cell.outputs;
    const visible = [];
    for (let position = 0; outputs && position < Math.min(outputs.length, 5); position++) {
      const output = outputs.get(position).toJSON();
      visible.push({type: output.output_type, ...clip(outputText(output), 4000)});
    }
    page.push({index, id: cell.id, type: cell.type, source: clip(cell.sharedModel.getSource(), 12000),
      outputs: visible, outputs_truncated: (outputs?.length ?? 0) > visible.length});
  }
  return {status: 'open', notebook: path, dirty: panel.context.model.dirty, cell_count: cells.length, cells: page,
    next_offset: offset + page.length < cells.length ? offset + page.length : null};
}

module.exports = {bindNotebook, readNotebook};
