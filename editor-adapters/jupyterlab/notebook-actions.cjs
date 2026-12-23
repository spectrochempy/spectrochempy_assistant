// These functions run in the retained JupyterLab renderer. Keep them self-contained.
function notebookActions(lab, panel, action, args, current, clip, saves) {
  const notebook = panel.content;
  const model = notebook.model;
  const cells = model.cells;
  const shared = model.sharedModel;
  const result = (status, data = {}) => ({status, revision: current.revision, ...data});
  const match = id => {
    const matches = [];
    for (let index = 0; index < cells.length; index++) {
      if (cells.get(index).id === id) matches.push(index);
    }
    return matches.length === 1 ? matches[0] : -1;
  };
  const cellIndex = args.cell_id == null ? -1 : match(args.cell_id);
  const cell = cellIndex === -1 ? null : cells.get(cellIndex);
  const kernel = () => panel.sessionContext?.session?.kernel;
  if (action === 'inspect_kernel' || action === 'lookup_api') {
    const target = kernel();
    const lookup = action === 'lookup_api';
    if (!target || target.status !== 'idle') return result(target?.status ?? 'not_connected', lookup ? {} : {objects: []});
    return target.requestExecute({
      code: '', silent: true, store_history: false, allow_stdin: false,
      user_expressions: lookup ? {lookup: args.kernelExpression} : {summary: args.kernelExpression},
    }).done.then(reply => {
      if (panel.isDisposed || target !== kernel()) return result('kernel_changed');
      const value = reply.content.user_expressions?.[lookup ? 'lookup' : 'summary'];
      if (value?.status !== 'ok') {
        return result(lookup ? 'lookup_unavailable' : 'inspection_unavailable',
          lookup ? {error: String(value?.evalue ?? '').slice(0, 300)} : {});
      }
      const data = value.data?.['application/json'];
      return lookup ? result('ok', {kernel_id: target.id, lookup: data ?? null}) :
        result('ok', {kernel_id: target.id, objects: data?.objects ?? [], truncated: data?.truncated ?? false});
    });
  }
  if (action === 'get_cell_outputs') {
    if (!cell) return result('cell_missing');
    const count = cell.outputs?.length ?? 0;
    const position = args.output;
    if (position >= count) return result('output_missing', {output_count: count});
    const output = cell.outputs.get(position).toJSON();
    const text = output.text ?? output.data?.['text/plain'] ??
      (output.output_type === 'error' ? (output.traceback ?? [output.ename, ': ', output.evalue]) : '');
    const png = output.data?.['image/png'];
    const validPng = typeof png === 'string' && png.length <= 960000 && png.startsWith('iVBORw0KGgo') &&
      png.length % 4 === 0 && /^[A-Za-z0-9+/]+={0,2}$/.test(png);
    return result('ok', {cell_id: cell.id, output: position, output_count: count,
      next_output: position + 1 < count ? position + 1 : null, output_type: output.output_type,
      ...clip(text, 4000, args.text_offset), png: validPng ? png : null, png_omitted: png != null && !validPng,
      retained_output: true, ...current.executionRecord?.(cellIndex)});
  }
  if (action === 'execute_cell') {
    const existing = current.attempts.get(args.attempt_id);
    if (existing) {
      if (existing.cell !== args.cell_id || existing.revision !== args.expected_revision) return result('attempt_conflict');
      return existing.result ?? result('unknown', {attempt_id: args.attempt_id, cell_id: args.cell_id});
    }
  }
  if (args.expected_revision !== current.revision) return result('revision_conflict');
  if (current.saving) return result('document_busy');
  if (action === 'save_notebook') {
    const command = 'scpy-installer:save-notebook-guarded';
    if (!saves || !lab.commands?.hasCommand(command)) return result('save_unavailable');
    if (saves.busy()) return result('document_busy');
    current.saving = true;
    const deadline = Date.now() + 12000;
    const includesUnsaved = panel.context.model.dirty;
    const base = panel.context.contentsModel;
    const sameVersion = (before, after) => before != null && after != null &&
      (before.hash && after.hash ? before.hash === after.hash :
        typeof before.last_modified === 'string' && before.last_modified === after.last_modified);
    const path = panel.context.path;
    const check = () => lab.serviceManager.contents.get(path, {content: false, hash: true});
    return saves.run(async save => {
      try {
        const disk = await check();
        if (Date.now() > deadline) return result('save_timeout');
        if (panel.isDisposed || panel.context.path !== path || current.revision !== args.expected_revision ||
            !sameVersion(base, panel.context.contentsModel)) {
          return result('revision_conflict');
        }
        if (!sameVersion(base, disk)) {
          return result('disk_conflict');
        }
        if (!disk.hash || !disk.hash_algorithm) return result('save_unavailable');
        const write = async model => {
          if (args.authorizeSave && !await args.authorizeSave()) {
            const error = new Error('The local notebook share ended before writing.');
            error.name = 'ModalCancelError';
            error.scpySaveStatus = 'cancelled';
            throw error;
          }
          if (panel.isDisposed || panel.context.path !== path || current.revision !== args.expected_revision) {
            const error = new Error('The live notebook changed before saving.');
            error.name = 'ModalCancelError';
            error.scpySaveStatus = 'revision_conflict';
            throw error;
          }
          return lab.commands.execute(command, {
            path, model, expected: {hash: disk.hash, hash_algorithm: disk.hash_algorithm}, studyId: args.studyId,
          });
        };
        return await saves.protect(write, async () => {
          await save();
          if (panel.isDisposed) return result('unknown');
          return result('ok', {includes_unsaved_edits: includesUnsaved, dirty: panel.context.model.dirty});
        });
      } catch (error) {
        if (error?.scpySaveStatus) return result(error.scpySaveStatus);
        if (error?.response?.status === 404 || /^Modal(?:Cancel|Duplicate)Error$/.test(error?.name)) {
          return result('disk_conflict');
        }
        return result('save_error');
      } finally {
        current.saving = false;
      }
    });
  }
  if (action === 'insert_cell') {
    if (args.anchor_id != null && cellIndex === -1) return result('cell_missing');
    const index = args.position === 'start' ? 0 : args.position === 'end' ? cells.length :
      cellIndex + (args.position === 'after' ? 1 : 0);
    const inserted = shared.insertCell(index, {cell_type: args.cell_type, source: args.source, metadata: {}});
    return result('ok', {cell_id: inserted.getId(), index});
  }
  if (!cell) return result('cell_missing');
  if (!['code', 'markdown'].includes(cell.type)) return result('unsupported_cell_type');
  if (action === 'update_cell') {
    cell.sharedModel.setSource(args.source);
    return result('ok', {cell_id: cell.id, outputs_may_be_stale: Boolean(cell.outputs?.length)});
  }
  if (action === 'delete_cell') {
    if (args.confirm !== true) return result('confirmation_required', {cell_id: cell.id});
    shared.deleteCell(cellIndex);
    return result('ok', {cell_id: args.cell_id});
  }
  if (action === 'execute_cell') {
    const target = kernel();
    if (cell.type !== 'code' || !cell.sharedModel.getSource().trim()) return result('invalid_code_cell');
    if (!target || target.status !== 'idle') return result(target?.status ?? 'not_connected');
    if (current.executing) return result('busy');
    const widget = notebook.widgets[cellIndex];
    if (widget?.model !== cell || typeof widget.constructor.execute !== 'function') return result('cell_unavailable');
    if (current.attempts.size >= 1024) return result('attempt_limit');
    const attempt = {revision: args.expected_revision, cell: cell.id};
    current.attempts.set(args.attempt_id, attempt);
    current.executing = true;
    const report = status => result(status, {cell_id: cell.id, attempt_id: args.attempt_id});
    let running;
    try {
      running = widget.constructor.execute(widget, panel.sessionContext);
    } catch (error) {
      running = Promise.reject(error);
    }
    const promise = Promise.resolve(running).then(reply => {
      if (panel.isDisposed || target !== kernel()) return report('unknown');
      const status = reply?.content?.status;
      if (status === 'ok') return report('ok');
      if (status === 'abort' || reply?.content?.ename === 'KeyboardInterrupt') return report('interrupted');
      return report(status === 'error' ? 'error' : 'unknown');
    }).catch(() => report('unknown')).then(outcome => {
      attempt.result = outcome;
      current.executing = false;
      return outcome;
    });
    let timer;
    return Promise.race([promise, new Promise(resolve => {
      timer = setTimeout(() => resolve(report('unknown')), 12000);
    })]).finally(() => clearTimeout(timer));
  }
  return result('unsupported_operation');
}

// Discover model options from the installed public signature. Do not call
// constructors or serialize arbitrary parameter values from a live instance.
const KERNEL_EXPRESSION = `__import__('IPython.display', fromlist=['JSON']).JSON(
 (lambda inspect: (lambda objects: {'objects': [
  {'name': name[:128], 'type': kind, **(
    {'shape': list(value.shape), 'dims': list(value.dims), 'units': str(value.units)[:80]}
    if kind == 'NDDataset' else
    {'constructor_parameters': [
      {'name': p.name, 'kind': p.kind.name, **(
        {'default_repr': repr(p.default)[:100]} if type(p.default) in (str,int,float,bool,type(None)) else {}
      )} for p in list(inspect.signature(type(value)).parameters.values())[:64]
    ]}
  )} for name, value, kind in objects[:32]], 'truncated': len(objects)>32})(
    [(name,value,type(value).__name__) for name,value in list(globals().items())
      if not name.startswith('_') and type(value).__module__.startswith('spectrochempy.')
      and (type(value).__name__=='NDDataset' or inspect.getattr_static(type(value),'get_params',None) is not None)]
  ))(__import__('inspect')))`;

const operations = {
  insert_cell: 'edit', update_cell: 'edit', delete_cell: 'edit', save_notebook: 'edit',
  execute_cell: 'execute', get_cell_outputs: null, inspect_kernel: null, lookup_api: null,
};

const API_TARGET = /^[A-Za-z][A-Za-z_0-9]{0,63}(?:\.[A-Za-z][A-Za-z_0-9]{0,63}){0,5}$/;
const API_NAME = /^[A-Za-z][A-Za-z_0-9]{0,63}$/;

// Fixed expression: validated names are embedded as literals and the helper
// performs the bounded lookup. It runs no cell and evaluates no notebook code.
function apiLookupExpression({target, members, parameter}) {
  const literal = value => value == null ? 'None' : JSON.stringify(value);
  return `__import__('IPython.display', fromlist=['JSON']).JSON(\n` +
    `  __import__('scpy_installer_save_bridge.api_lookup', fromlist=['lookup']).lookup(\n` +
    `    globals(), target=${JSON.stringify(target)}, prefix=${literal(members)}, parameter=${literal(parameter)}))`;
}

function notebookRequest(action, request) {
  const {expected_revision, cell_id, anchor_id, position, cell_type, source, confirm, attempt_id,
    output = 0, text_offset = 0, target, members, parameter} = request;
  const id = value => typeof value === 'string' && value.length > 0 && value.length <= 128;
  const offset = value => Number.isInteger(value) && value >= 0 && value < 1_000_000_000;
  if (operations[action] && !id(expected_revision)) throw new Error('Read the notebook to obtain its current revision.');
  if (action === 'lookup_api') {
    if (typeof target !== 'string' || target.length > 160 || !API_TARGET.test(target)) {
      throw new Error('Use a public dotted name of at most 160 characters, without private or special names.');
    }
    if (members != null && (typeof members !== 'string' || members !== '' && !API_NAME.test(members))) {
      throw new Error('Use a public member prefix or an empty string.');
    }
    if (parameter != null && (typeof parameter !== 'string' || !API_NAME.test(parameter))) {
      throw new Error('Use a public parameter name.');
    }
    if (members != null && parameter != null) throw new Error('Choose members or a parameter, not both.');
    return {kernelExpression: apiLookupExpression({target, members, parameter}),
      target, members: members ?? null, parameter: parameter ?? null};
  }
  if (['update_cell', 'delete_cell', 'execute_cell', 'get_cell_outputs'].includes(action) && !id(cell_id)) {
    throw new Error('Provide a stable cell ID from the notebook read.');
  }
  if (action === 'insert_cell') {
    if (!['code', 'markdown'].includes(cell_type) || !['start', 'end', 'before', 'after'].includes(position) ||
        (['before', 'after'].includes(position) ? !id(anchor_id) : anchor_id != null)) {
      throw new Error('Provide a code or Markdown type and a position with an anchor only for before or after.');
    }
  }
  if (['insert_cell', 'update_cell'].includes(action) && (typeof source !== 'string' || source.length > 48000 || !source.isWellFormed())) {
    throw new Error('Provide valid Unicode cell source of up to 48,000 UTF-16 units.');
  }
  if (action === 'execute_cell' && !id(attempt_id)) throw new Error('Provide an execution attempt ID.');
  if (action === 'get_cell_outputs' && (!offset(output) || !offset(text_offset))) throw new Error('Provide non-negative output and text offsets.');
  return {expected_revision, cell_id: action === 'insert_cell' ? anchor_id : cell_id, anchor_id, position,
    cell_type, source, confirm, attempt_id, output, text_offset, kernelExpression: KERNEL_EXPRESSION};
}

module.exports = {notebookActions, notebookRequest, operations};
