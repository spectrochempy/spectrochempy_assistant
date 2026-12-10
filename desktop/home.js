const $ = id => document.getElementById(id);
let busy = false;
let ready = false;
let selectedWorkspace = false;
let refreshRequested = false;

function controls() {
  for (const button of document.querySelectorAll('button')) button.disabled = busy;
  for (const id of ['create', 'stop']) $(id).disabled = busy || !ready;
  $('manage').disabled = busy || !selectedWorkspace;
  $('resume').disabled = busy || !ready;
  window.updateSettingsControls?.(busy, ready, selectedWorkspace);
}

async function perform(label, operation) {
  if (busy) return;
  busy = true;
  controls();
  $('status').textContent = label;
  try {
    const message = await operation();
    $('status').textContent = message || '';
  } catch (error) {
    $('status').textContent = error.message || 'Operation failed. Open Manage software for recovery.';
  } finally {
    busy = false;
    controls();
    if (refreshRequested) {refreshRequested = false; queueMicrotask(requestRefresh);}
  }
}

async function refresh() {
  const state = await window.assistant.status();
  ready = state.status === 'ready';
  selectedWorkspace = Boolean(state.root);
  $('workspace').textContent = state.root || 'Choose an installed workspace to begin.';
  $('versions').textContent = selectedWorkspace && !ready ? `Workspace status: ${state.status}. Open Manage software for recovery.` : state.inventory_error || (state.versions || []).map(x => `${x.name} ${x.version}`).join(' · ');
  $('resume').hidden = !state.hasStudy;
  $('studies').replaceChildren();
  for (const item of state.studies || []) {
    const button = document.createElement('button');
    button.className = 'study';
    button.title = 'Open this study in the installed local JupyterLab';
    button.textContent = item.title;
    const detail = document.createElement('small');
    detail.textContent = item.name;
    button.append(detail);
    button.onclick = () => perform('Opening study…', () => window.assistant.openStudy(item.name));
    $('studies').append(button);
  }
  if (!state.studies?.length) $('studies').textContent = ready ? 'No studies yet.' : 'No ready workspace selected.';
  controls();
}

$('choose').onclick = () => perform('Reading workspace…', async () => { await window.assistant.chooseWorkspace(); await refresh(); return checkStartupUpdates(); });
$('refresh').onclick = () => perform('Refreshing…', refresh);
$('manage').onclick = () => window.openWorkspaceSettings();
$('new-workspace').onclick = () => window.openNewWorkspace();
$('resume').onclick = () => perform('Returning to study…', () => window.assistant.resumeStudy());
$('stop').onclick = () => perform('Preparing safe stop…', async () => { const result = await window.assistant.stopWorkspace(); await refresh(); return result; });
$('new-study').onsubmit = event => {
  event.preventDefault();
  perform('Creating study…', async () => { await window.assistant.createStudy($('title').value); $('title').value = ''; await refresh(); return 'Study created. Select it to open.'; });
};
function requestRefresh() {
  if (busy) {refreshRequested = true; return;}
  return perform('Refreshing…', async () => {await refresh(); await window.refreshWorkspaceSettings?.();});
}
window.assistant.onHome(() => {window.showWorkspaceHome?.(); requestRefresh();});
window.assistant.onRefresh?.(requestRefresh);
async function checkStartupUpdates() {
  if (!selectedWorkspace || !window.assistant.settings) return '';
  const result = await window.assistant.settings('startup');
  if (result.changed) await refresh();
  return result.message;
}
perform('Reading workspace…', async () => {await refresh(); return checkStartupUpdates();});
