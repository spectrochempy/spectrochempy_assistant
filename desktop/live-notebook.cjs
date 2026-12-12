function readNotebook(origin, path, offset) {
  if (window.location.origin !== origin) return {status: 'unavailable'};
  const lab = window.jupyterapp || window.jupyterlab;
  const panel = lab && [...lab.shell.widgets('main')].find(widget =>
    widget.context?.path === path && widget.content?.model?.cells && !widget.isDisposed);
  if (!panel) return {status: 'notebook_closed', notebook: path};
  const cells = panel.content.model.cells;
  const clip = (value, limit) => {
    const text = Array.isArray(value) ? value.join('') : typeof value === 'string' ? value : '';
    return {text: text.slice(0, limit), truncated: text.length > limit};
  };
  const page = [];
  for (let index = offset; index < Math.min(offset + 5, cells.length); index++) {
    const cell = cells.get(index);
    const outputs = cell.outputs;
    const visible = [];
    for (let position = 0; outputs && position < Math.min(outputs.length, 5); position++) {
      const output = outputs.get(position).toJSON();
      const text = output.text ?? output.data?.['text/plain'] ??
        (output.output_type === 'error' ? [output.ename, ': ', output.evalue] : '');
      visible.push({type: output.output_type, ...clip(text, 4000)});
    }
    page.push({index, id: cell.id, type: cell.type, source: clip(cell.sharedModel.getSource(), 12000),
      outputs: visible, outputs_truncated: (outputs?.length ?? 0) > visible.length});
  }
  return {status: 'open', notebook: path, dirty: panel.context.model.dirty, cell_count: cells.length, cells: page,
    next_offset: offset + page.length < cells.length ? offset + page.length : null};
}

module.exports = {readNotebook};
