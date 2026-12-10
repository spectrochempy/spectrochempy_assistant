const $ = id => document.getElementById(id);
let busy = false;
let ready = false;
let selectedWorkspace = false;
let refreshRequested = false;
let examples;
const systemTheme = matchMedia('(prefers-color-scheme: dark)');

function applyTheme() {
  const theme = $('theme').value;
  document.documentElement.dataset.theme = theme === 'system' ? (systemTheme.matches ? 'dark' : 'light') : theme;
}
systemTheme.addEventListener('change', applyTheme);
applyTheme();

function controls() {
  for (const button of document.querySelectorAll('button')) button.disabled = busy;
  for (const id of ['create', 'start-study', 'start-template', 'open-study', 'copy-demo', 'stop']) $(id).disabled = busy || !ready;
  $('theme').disabled = busy;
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
  $('workspace').textContent = state.workspaceName || state.root || 'Choose an installed workspace to begin.';
  $('workspace').title = state.root || '';
  $('theme').value = state.theme || 'system';
  applyTheme();
  $('choose').textContent = selectedWorkspace ? 'Change…' : 'Choose workspace…';
  $('new-workspace').hidden = selectedWorkspace;
  $('versions').textContent = selectedWorkspace && !ready ? `Workspace status: ${state.status}. Open Manage software for recovery.` : state.inventory_error || (state.versions || []).map(x => `${x.name} ${x.version}`).join(' · ');
  $('resume').hidden = !state.hasStudy;
  $('studies').replaceChildren();
  for (const item of state.studies || []) {
    const button = document.createElement('button');
    button.className = 'study';
    button.title = 'Open this study in the installed local JupyterLab';
    button.textContent = item.title;
    const detail = document.createElement('small');
    detail.textContent = item.opened ? new Date(item.opened).toLocaleDateString() : item.name;
    button.append(detail);
    button.onclick = () => perform('Opening study…', () => window.assistant.openStudy(item.name));
    $('studies').append(button);
  }
  const empty = !state.studies?.length;
  $('demo-card').hidden = !empty;
  $('help-demo').hidden = empty;
  if (empty) $('studies').textContent = ready ? 'No studies yet.' : 'Choose or create a workspace to start a study.';
  controls();
}

$('choose').onclick = () => perform('Reading workspace…', async () => { await window.assistant.chooseWorkspace(); await refresh(); return checkStartupUpdates(); });
$('refresh').onclick = () => perform('Refreshing…', refresh);
$('manage').onclick = () => window.openWorkspaceSettings();
$('new-workspace').onclick = () => window.openNewWorkspace();
$('resume').onclick = () => perform('Returning to study…', () => window.assistant.resumeStudy());
$('stop').onclick = () => perform('Preparing safe stop…', async () => { const result = await window.assistant.stopWorkspace(); await refresh(); return result; });
$('theme').onchange = () => perform('Applying theme…', async () => {
  try {
    await window.assistant.setTheme($('theme').value);
    applyTheme();
  } catch (error) {
    await refresh();
    throw error;
  }
});
$('open-study').onclick = () => perform('Choosing study…', () => window.assistant.pickStudy());
for (const button of document.querySelectorAll('[data-resource]')) {
  button.onclick = () => perform('', () => window.assistant.openResource(button.dataset.resource));
}

const studyDialog = $('study-dialog');
function showStudyDialog(title, mode) {
  $('study-dialog-heading').textContent = title;
  $('template-field').hidden = mode !== 'template';
  $('new-study').dataset.mode = mode;
  $('title').value = mode === 'demo' ? 'Example FTIR study' : '';
  $('study-error').textContent = '';
  studyDialog.showModal();
}
$('start-study').onclick = () => showStudyDialog('New study', 'blank');
$('start-template').onclick = () => perform('Loading templates…', async () => {
  examples ??= await window.assistant.examples();
  $('template').replaceChildren(...Object.entries(examples.templates).map(([id, entry]) => new Option(entry.title, id)));
  showStudyDialog('Start from a template', 'template');
});
$('gallery-example').onclick = () => perform('', async () => {
  $('study-error').textContent = '';
  try {
    await window.assistant.openGallery($('template').value);
  } catch (error) {
    $('study-error').textContent = error.message;
  }
});
$('cancel-study').onclick = () => studyDialog.close();
studyDialog.addEventListener('cancel', event => { if (busy) event.preventDefault(); });
$('new-study').onsubmit = event => {
  event.preventDefault();
  const mode = event.currentTarget.dataset.mode;
  const template = mode === 'template' ? $('template').value : mode === 'demo' ? 'demo' : undefined;
  $('study-error').textContent = '';
  perform('Creating study…', async () => {
    try {
      await window.assistant.createStudy($('title').value, template);
    } catch (error) {
      $('study-error').textContent = error.message;
      return;
    }
    studyDialog.close();
    await refresh();
    return 'Study created. Select it to open.';
  });
};

function drawSpectrum(points) {
  const canvas = $('demo-spectrum');
  const ctx = canvas.getContext('2d');
  const css = getComputedStyle(document.documentElement);
  const x = value => 54 + (4000 - value) * 552 / 3400;
  const y = value => 204 - value * 200;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.strokeStyle = ctx.fillStyle = css.getPropertyValue('--text');
  ctx.font = '14px system-ui';
  ctx.beginPath();
  ctx.moveTo(54, 24);
  ctx.lineTo(54, 204);
  ctx.lineTo(606, 204);
  ctx.stroke();
  for (const value of [4000, 3000, 2000, 1000, 600]) ctx.fillText(value, x(value) - 13, 222);
  for (const value of [0, 0.4, 0.8]) ctx.fillText(value, 24, y(value) + 4);
  ctx.fillText('Absorbance', 12, 16);
  ctx.fillText('Wavenumber (cm⁻¹)', 259, 244);
  ctx.strokeStyle = css.getPropertyValue('--link');
  ctx.lineWidth = 2;
  ctx.beginPath();
  points.forEach(([wavenumber, absorbance], index) => {
    if (index === 0) ctx.moveTo(x(wavenumber), y(absorbance));
    else ctx.lineTo(x(wavenumber), y(absorbance));
  });
  ctx.stroke();
}
function showDemo() {
  return perform('Loading example…', async () => {
    examples ??= await window.assistant.examples();
    $('demo-dialog').showModal();
    drawSpectrum(examples.spectrum);
  });
}
$('open-demo').onclick = $('help-demo').onclick = showDemo;
$('close-demo').onclick = () => $('demo-dialog').close();
$('copy-demo').onclick = () => {
  $('demo-dialog').close();
  showStudyDialog('Copy the example study', 'demo');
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
