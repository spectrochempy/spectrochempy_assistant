function coordinateNotebookSaves(context) {
  // JupyterLab 4.6 creates the snapshot and handles dirty-state transitions
  // in Context._save, then delegates the actual contents write to _maybeSave.
  if (typeof context._maybeSave !== 'function') return null;
  const save = context.save.bind(context);
  let pending;
  const run = operation => {
    const next = pending ? pending.catch(() => {}).then(() => operation(save)) : Promise.resolve().then(() => operation(save));
    pending = next;
    const clear = () => {if (pending === next) pending = undefined;};
    next.then(clear, clear);
    return next;
  };
  context.save = () => run(nativeSave => nativeSave());
  return {
    run,
    busy: () => Boolean(pending),
    async protect(write, operation) {
      // Only this context uses the guarded writer. Other contexts' Save As
      // and the shared ContentsManager continue to use their native paths.
      const nativeWrite = context._maybeSave;
      context._maybeSave = write;
      try {return await operation();}
      finally {context._maybeSave = nativeWrite;}
    },
  };
}

function bindNotebook(widget, studyId, alreadyOpen, initialStudyId = null, coordinate = null) {
  if (!studyId) return true;
  const bindings = window.scpyDesktopNotebookStudies ??= new WeakMap();
  const previous = bindings.get(widget);
  if (previous !== undefined ? previous !== studyId : alreadyOpen && initialStudyId !== studyId) return false;
  bindings.set(widget, studyId);
  if (coordinate && typeof widget.context.save === 'function') {
    const contexts = window.scpyDesktopNotebookSaves ??= new WeakMap();
    if (!contexts.has(widget.context)) contexts.set(widget.context, coordinate(widget.context));
  }
  return true;
}

function readNotebook(origin, path, offset, detail = null, studyId = null, operation = null, application = null, preferredPanel = null) {
  if (window.location.origin !== origin) return {status: 'unavailable'};
  const lab = application || window.jupyterapp || window.jupyterlab;
  const panels = lab ? [...lab.shell.widgets('main')].filter(widget =>
    (!preferredPanel || widget === preferredPanel) && widget.context?.path === path && widget.content?.model?.cells && !widget.isDisposed) : [];
  if (!panels.length) return {status: 'notebook_closed', notebook: path};
  const matching = panels.filter(widget => window.scpyDesktopNotebookStudies?.get(widget) === studyId);
  const [panel] = matching;
  if (operation && matching.length !== 1 && matching.length > 0) return {status: 'notebook_ambiguous'};
  if (!panel) return {status: 'notebook_unbound', notebook: path};
  const model = panel.content.model;
  const revisions = window.scpyDesktopNotebookRevisions ??= new WeakMap();
  let current = revisions.get(panel);
  if (!current) {
    const changed = () => {current.revision = window.crypto.randomUUID();};
    const kernelStatus = (_sender, status) => {
      if (['restarting', 'autorestarting', 'terminating', 'dead'].includes(status)) changed();
    };
    current = {revision: window.crypto.randomUUID(), attempts: new Map()};
    revisions.set(panel, current);
    model.contentChanged?.connect(changed);
    panel.context.pathChanged?.connect(changed);
    panel.sessionContext?.kernelChanged?.connect(changed);
    panel.sessionContext?.statusChanged?.connect(kernelStatus);
    panel.disposed?.connect(() => {
      model.contentChanged?.disconnect(changed);
      panel.context.pathChanged?.disconnect(changed);
      panel.sessionContext?.kernelChanged?.disconnect(changed);
      panel.sessionContext?.statusChanged?.disconnect(kernelStatus);
    });
  }
  const cells = model.cells;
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
  // Notebook evidence only. A recorded count can survive kernel restarts.
  current.executionRecord = index => {
    let count = 0, pending = false;
    for (let i = 0; i <= index; i++) {
      const cell = cells.get(i);
      if (cell.type !== 'code' || !cell.sharedModel.getSource().trim()) continue;
      const n = cell.executionCount;
      let state = 'recorded';
      if (cell.executionState === 'running') state = 'running';
      else if (cell.isDirty && n) state = 'edited';
      else if (!n) state = 'unrecorded';
      else if (pending || n <= count) state = 'rerun';
      for (let j = 0; j < cell.outputs?.length && state !== 'running'; j++) {
        if (cell.outputs.get(j).type === 'error') state = 'error';
      }
      if (i === index) return {execution_record: state, execution_count: n ?? null};
      pending ||= state !== 'recorded';
      count = n;
    }
    return {};
  };
  if (operation) return operation(lab, panel, current, clip, window.scpyDesktopNotebookSaves?.get(panel.context));
  if (detail) {
    const {cell: index, output: position, textOffset} = detail;
    if (index >= cells.length) return {status: 'cell_missing'};
    const cell = cells.get(index);
    const outputCount = cell.outputs?.length ?? 0;
    const result = {status: 'open', revision: current.revision, index, id: cell.id, type: cell.type, output_count: outputCount, ...current.executionRecord(index)};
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
    page.push({index, ...current.executionRecord(index), id: cell.id, type: cell.type, source: clip(cell.sharedModel.getSource(), 12000),
      outputs: visible, outputs_truncated: (outputs?.length ?? 0) > visible.length});
  }
  return {status: 'open', notebook: path, revision: current.revision, dirty: panel.context.model.dirty, cell_count: cells.length, cells: page,
    next_offset: offset + page.length < cells.length ? offset + page.length : null};
}

module.exports = {bindNotebook, readNotebook, coordinateNotebookSaves};
