function coordinateNotebookSaves(context, contents, managers = new WeakMap()) {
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
  if (!managers.has(contents)) {
    const read = contents.get.bind(contents);
    const write = contents.save.bind(contents);
    const checks = new Map();
    const conflict = () => {
      const error = new Error('The saved notebook changed before writing.');
      error.name = 'ModalCancelError';
      return error;
    };
    managers.set(contents, {read, checks});
    contents.get = async (path, options) => {
      const check = checks.get(path);
      if (!check || options?.content !== false || options?.hash !== true) return read(path, options);
      if (check.written) return check.written;
      let disk;
      try {disk = await read(path, options);}
      catch (error) {
        if (error?.response?.status === 404) throw conflict();
        throw error;
      }
      // A guarded save reports a conflict without offering a native Revert
      // dialog that would discard the live document.
      if (!check.verify(disk)) throw conflict();
      return disk;
    };
    contents.save = (path, options) => {
      const check = checks.get(path);
      if (!check) return write(path, options);
      const guarded = async () => {
        let disk;
        try {disk = await read(path, {content: false, hash: true});}
        catch (error) {
          if (error?.response?.status === 404) throw conflict();
          throw error;
        }
        if (!check.verify(disk)) throw conflict();
        const saved = await check.write(path, options);
        check.written = saved;
        return saved;
      };
      const next = check.pending ? check.pending.catch(() => {}).then(guarded) : guarded();
      check.pending = next;
      return next;
    };
  }
  const {read, checks} = managers.get(contents);
  return {
    run,
    metadata: path => read(path, {content: false, hash: true}),
    busy: () => Boolean(pending),
    async protect(path, verify, writeGuarded, operation) {
      if (checks.has(path)) return {status: 'document_busy'};
      const check = {verify, write: writeGuarded};
      const guardedPaths = new Set([path]);
      const renamed = (_sender, next) => {
        if (checks.has(next)) return;
        checks.set(next, check);
        guardedPaths.add(next);
      };
      checks.set(path, check);
      context.pathChanged?.connect(renamed);
      try {return await operation();}
      finally {
        context.pathChanged?.disconnect(renamed);
        for (const guardedPath of guardedPaths) checks.delete(guardedPath);
      }
    },
  };
}

function bindNotebook(widget, studyId, alreadyOpen, initialStudyId = null, coordinate = null, contents = null) {
  if (!studyId) return true;
  const bindings = window.scpyDesktopNotebookStudies ??= new WeakMap();
  const previous = bindings.get(widget);
  if (previous !== undefined ? previous !== studyId : alreadyOpen && initialStudyId !== studyId) return false;
  bindings.set(widget, studyId);
  if (coordinate && typeof widget.context.save === 'function' && typeof contents?.save === 'function') {
    const contexts = window.scpyDesktopNotebookSaves ??= new WeakMap();
    const managers = window.scpyDesktopContentsChecks ??= new WeakMap();
    if (!contexts.has(widget.context)) contexts.set(widget.context, coordinate(widget.context, contents, managers));
  }
  return true;
}

function readNotebook(origin, path, offset, detail = null, studyId = null, operation = null) {
  if (window.location.origin !== origin) return {status: 'unavailable'};
  const lab = window.jupyterapp || window.jupyterlab;
  const panels = lab ? [...lab.shell.widgets('main')].filter(widget =>
    widget.context?.path === path && widget.content?.model?.cells && !widget.isDisposed) : [];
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
  if (operation) return operation(lab, panel, current, clip, window.scpyDesktopNotebookSaves?.get(panel.context));
  if (detail) {
    const {cell: index, output: position, textOffset} = detail;
    if (index >= cells.length) return {status: 'cell_missing'};
    const cell = cells.get(index);
    const outputCount = cell.outputs?.length ?? 0;
    const result = {status: 'open', revision: current.revision, index, id: cell.id, type: cell.type, output_count: outputCount};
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
  return {status: 'open', notebook: path, revision: current.revision, dirty: panel.context.model.dirty, cell_count: cells.length, cells: page,
    next_offset: offset + page.length < cells.length ? offset + page.length : null};
}

module.exports = {bindNotebook, readNotebook, coordinateNotebookSaves};
