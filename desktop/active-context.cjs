const {isDeepStrictEqual} = require('node:util');
const {withTimeout} = require('./lifecycle.cjs');

// Executed inside the embedded Lab view. Older panels don't expose selection.
function readSelection(origin) {
  if (window.location.origin !== origin) return {status: 'unavailable'};
  const lab = window.jupyterapp || window.jupyterlab;
  const command = 'scpy-assistant:study-selection';
  return lab?.commands.hasCommand(command) ? lab.commands.execute(command) : {status: 'unsupported'};
}

async function activeContext(contents, origin, stillActive, metadata) {
  const script = `(${readSelection.toString()})(${JSON.stringify(origin)})`;
  const read = () => withTimeout(contents.executeJavaScript(script), 2500, 'Selection timed out.');
  try {
    const selection = await read();
    if (!stillActive()) return {status: 'changed'};
    if (selection.status !== 'selected') return {status: selection.status};
    const {study, study_id, notebook, active_notebook, active_cell, title} = selection;
    if (typeof study !== 'string' || !/^studies\/[a-zA-Z0-9_-]+$/.test(study) ||
        typeof study_id !== 'string' || !study_id || study_id.startsWith('-')) return {status: 'unavailable'};
    const saved = await metadata('agent-context', ['--study', study, '--study-id', study_id]);
    if (saved.study !== study || saved.study_id !== study_id || saved.notebook !== notebook ||
        (active_notebook && active_notebook !== notebook) || !stillActive() ||
        !isDeepStrictEqual(selection, await read()) || !stillActive()) return {status: 'changed'};
    return {status: 'selected', study, study_id, title, notebook, active_notebook, active_cell,
      focus: saved.focus ?? null, context_revision: saved.context_revision};
  } catch {
    return {status: 'unavailable'};
  }
}

module.exports = {activeContext};
