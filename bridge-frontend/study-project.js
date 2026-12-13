// Explicit requests only. Rendering the inventory never touches the notebook kernel.
export async function projectAction(widget, kernelId, request) {
  const kernel = widget?.sessionContext?.session?.kernel;
  if (!kernel || kernel.id !== kernelId || kernel.status !== 'idle') {
    throw new Error('Open the study notebook and wait for an idle kernel.');
  }
  const payload = JSON.stringify(JSON.stringify(request));
  const shell = request.action === 'restore' || request.trial?.cell_paths ? ', get_ipython()' : '';
  const expression = `__import__('IPython.display', fromlist=['JSON']).JSON(` +
    `__import__('scpy_installer_save_bridge.study_project', fromlist=['project_action']).project_action(` +
    `get_ipython().user_ns, __import__('json').loads(${payload})${shell}))`;
  const reply = await kernel.requestExecute({code:'', silent:true, store_history:false,
    user_expressions:{scpy_project:expression}}).done;
  if (widget.sessionContext.session?.kernel?.id !== kernelId) {
    throw new Error('Kernel changed. Refresh the study before retrying.');
  }
  const result = reply.content.user_expressions?.scpy_project;
  if (result?.ename === 'ModuleNotFoundError') {
    throw new Error('Use a notebook kernel with SpectroChemPy and the Assistant extension installed.');
  }
  const value = result?.data?.['application/json'];
  if (result?.status !== 'ok' || !value) {
    throw new Error(result?.evalue || 'Project action failed. Refresh before retrying.');
  }
  return value;
}

// study.json is editable and may have been partially restored. Keep a damaged
// index out of both views without treating it as an empty, writable project.
export function validProject(index) {
  const record = value => value !== null && typeof value === 'object' && !Array.isArray(value);
  const strings = (value, fields) => record(value) && fields.every(key => typeof value[key] === 'string');
  if (!strings(index, ['path','sha256']) || !record(index.datasets)) return false;
  const {datasets, groups = {}, trials = []} = index;
  if (!record(groups) || !Object.values(groups).every(label => typeof label === 'string')) return false;
  if (!Object.values(datasets).every(entry =>
    strings(entry, ['variable','saved','units','fingerprint']) &&
    Array.isArray(entry.shape) && entry.shape.every(Number.isInteger) &&
    (entry.focus == null || strings(entry.focus, ['id','target'])))) return false;
  return Array.isArray(trials) && trials.every(trial =>
    strings(trial, ['id','label','saved','parameters','observation','path','sha256','spectrochempy']) &&
    /^[a-f0-9]{32}$/.test(trial.id) &&
    (trial.diagnostics == null || typeof trial.diagnostics === 'string') &&
    (trial.cell == null || validCell(trial.cell)) &&
    (trial.cell_paths == null || (record(trial.cell_paths) &&
      Object.values(trial.cell_paths).every(path => Array.isArray(path) && path.length > 0 && path.every(validCell)))) &&
    record(trial.inputs) && record(trial.outputs) &&
    (trial.result_diagnostics === undefined || (Array.isArray(trial.result_diagnostics) &&
      trial.result_diagnostics.every(match =>
        strings(match, ['output','variable','fingerprint','method','source']) &&
        Object.hasOwn(trial.outputs,match.output) && Object.hasOwn(datasets,match.output) &&
        trial.outputs[match.output] === match.fingerprint &&
        datasets[match.output].fingerprint === match.fingerprint &&
        datasets[match.output].variable === match.variable &&
        Array.isArray(match.roles) && match.roles.every(role=>typeof role === 'string') &&
        record(match.metrics) && Object.values(match.metrics).every(metric=>record(metric) &&
          (metric.units === undefined || typeof metric.units === 'string') &&
          (Array.isArray(metric.value) ? metric.value : [metric.value]).every(value =>
            value === null || ['string','boolean','number'].includes(typeof value)))))) &&
    (trial.restored_inputs == null || (record(trial.restored_inputs) &&
      Object.entries(trial.restored_inputs).every(([name,inputs]) => record(inputs) &&
        Object.entries(trial.outputs).some(([key,hash]) => Object.hasOwn(datasets,key) &&
          datasets[key].variable === name && datasets[key].fingerprint === hash) &&
        Object.entries(inputs).every(([key,hash]) => typeof hash === 'string' && trial.inputs[key] === hash &&
          Object.hasOwn(datasets,key) && datasets[key].fingerprint === hash)))) &&
    (trial.parent_trials == null || (record(trial.parent_trials) &&
      Object.values(trial.parent_trials).every(id => typeof id === 'string' && /^[a-f0-9]{32}$/.test(id)))) &&
    (trial.workflow == null || strings(trial.workflow, ['id','title','step'])));
}

function validCell(cell) {
  return cell != null && typeof cell.id === 'string' && /^[a-zA-Z0-9_-]{1,64}$/.test(cell.id) &&
    Number.isSafeInteger(cell.execution) && cell.execution > 0 &&
    typeof cell.sha256 === 'string' && /^[a-f0-9]{64}$/.test(cell.sha256);
}

// Match the live editor by execution count, independently of notebook order.
function indexedCells(widget) {
  const cells = widget.content?.model?.cells;
  const index = new Map();
  for (let i = 0; i < (cells?.length || 0); i++) {
    const cell = cells.get(i);
    if (cell.type !== 'code' || !cell.executionCount) continue;
    const n = cell.executionCount;
    if (!index.has(n)) index.set(n,[]);
    index.get(n).push(cell);
  }
  return index;
}

function uniqueMatch(cells, source) {
  const matching = cells.filter(cell => cell.sharedModel.getSource().replace(/\n+$/, '') === source);
  if (matching.length !== 1) return null;
  const [cell] = matching;
  for (let j = 0; j < cell.outputs.length; j++) {
    if (cell.outputs.get(j).type === 'error') return null;
  }
  return cell;
}

export async function assignmentCandidate(widget, paths) {
  if (!paths || !globalThis.crypto?.subtle) return null;
  const cells = indexedCells(widget);
  const verified = new Map();
  // After restart an older cell can still display the same execution number.
  // Match by both number and source, rejecting duplicate matches.
  const executions = new Map(Object.values(paths).flat().map(ref => [ref.execution,ref.sha256]));
  await Promise.all([...executions].map(async ([execution,sha256]) => {
    const group = cells.get(execution) || [];
    for (const candidate of group) {
      const source = candidate.sharedModel.getSource();
      if (source.length > 100000) continue;
      const normalized = source.replace(/\n+$/, '');
      const hash = new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(normalized)));
      if (Array.from(hash,b => b.toString(16).padStart(2,'0')).join('') !== sha256) continue;
      const cell = uniqueMatch(group,normalized);
      if (cell === candidate) verified.set(execution,{cell,source,sha256,normalized});
      break;
    }
  }));
  const matched = new Map();
  for (const [name,path] of Object.entries(paths)) {
    const refs = path.map(({execution,sha256}) => {
      const match = verified.get(execution);
      if (match?.sha256 !== sha256) return null;
      return {id:match.cell.id,execution,sha256};
    });
    if (refs.length && refs.every(validCell)) matched.set(name,refs);
  }
  if (!matched.size) return null;
  return {
    select(names) {
      if (!names.length || !names.every(name => matched.has(name))) return null;
      return Object.fromEntries(names.map(name => [name,matched.get(name)]));
    },
    unchanged(selection) {
      const current = indexedCells(widget);
      return Object.values(selection).flat().every(({execution,id}) => {
        const {cell,source,normalized} = verified.get(execution);
        return uniqueMatch(current.get(execution) || [],normalized) === cell &&
          cell.id === id && cell.sharedModel.getSource() === source;
      });
    }
  };
}

// Only propose inputs for selected outputs whose full cell paths matched.
export function restoredInputs(paths, origins, datasets, selected = null) {
  const result = [];
  for (const name of Object.keys(paths || {})) {
    const inputs = Object.entries(origins?.[name] || {}).filter(([key,hash]) =>
      datasets?.[key]?.fingerprint === hash && (!selected || selected.includes(key)));
    if (inputs.length) result.push([name,Object.fromEntries(inputs)]);
  }
  return Object.fromEntries(result);
}
