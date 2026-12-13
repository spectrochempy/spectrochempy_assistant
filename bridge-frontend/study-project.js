// Explicit requests only. Rendering the inventory never touches the notebook kernel.
export async function projectAction(widget, kernelId, request) {
  const kernel = widget?.sessionContext?.session?.kernel;
  if (!kernel || kernel.id !== kernelId || kernel.status !== 'idle') {
    throw new Error('Open the study notebook and wait for an idle kernel.');
  }
  const payload = JSON.stringify(JSON.stringify(request));
  const expression = `__import__('IPython.display', fromlist=['JSON']).JSON(` +
    `__import__('scpy_installer_save_bridge.study_project', fromlist=['project_action']).project_action(` +
    `get_ipython().user_ns, __import__('json').loads(${payload})))`;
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
    record(trial.inputs) && record(trial.outputs) &&
    (trial.workflow == null || strings(trial.workflow, ['id','title','step'])));
}
