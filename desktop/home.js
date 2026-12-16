const $ = id => document.getElementById(id);
let busy = false;
let ready = false;
let selectedWorkspace = false;
let refreshId = 0;
let refreshRequested = false;
let resourceImporting = false;
let resourceBackAvailable = false;
let examples;
let exampleMode = 'demo';
const systemTheme = matchMedia('(prefers-color-scheme: dark)');

function applyTheme() {
  const theme = $('theme').value;
  document.documentElement.dataset.theme = theme === 'system' ? (systemTheme.matches ? 'dark' : 'light') : theme;
}
systemTheme.addEventListener('change', applyTheme);
applyTheme();

function controls() {
  const working = busy || resourceImporting;
  document.documentElement.dataset.busy = String(working);
  $('status').setAttribute?.('aria-busy', String(working));
  for (const button of document.querySelectorAll('button')) if (!button.closest?.('#progress-window, #progress-banner')) button.disabled = busy;
  for (const id of ['start-study', 'open-study', 'copy-demo', 'stop']) $(id).disabled = busy || !ready;
  $('create').disabled = busy || !(ready || galleryDraftId);
  $('theme').disabled = busy;
  $('resource-back').disabled = busy || !resourceBackAvailable;
  $('resource-import').disabled = busy || resourceImporting || Boolean(suspendedResourceDialog);
  $('manage').disabled = busy || !selectedWorkspace;
  $('demo-card-workspace').hidden = ready;
  $('demo-workspace-hint').hidden = ready;
  $('demo-create-workspace').hidden = ready;
  $('demo-choose-workspace').hidden = ready;
  $('copy-demo').hidden = !ready;
  $('resume').disabled = busy || !ready;
  $('copy-workspace').disabled = busy || !ready;
  window.updateSettingsControls?.(busy, ready, selectedWorkspace);
  window.updateUpdateControls?.(busy);
}

async function perform(label, operation) {
  if (busy) return;
  busy = true;
  controls();
  $('status').textContent = label || 'Working…';
  const progress = window.operationProgress?.start(label);
  let failure;
  try {
    const message = await operation();
    $('status').textContent = message || '';
  } catch (error) {
    failure = error.message || 'Operation failed. Open Manage software for recovery.';
    $('status').textContent = failure;
  } finally {
    progress?.finish(failure);
    busy = false;
    controls();
    if (refreshRequested) {refreshRequested = false; queueMicrotask(()=>requestRefresh(true));}
  }
}

async function refresh() {
  const id = ++refreshId;
  const state = await window.assistant.status();
  if (id !== refreshId) return;
  $('app-version').textContent = state.appVersion ? 'v' + state.appVersion + (state.isDev ? ' · Dev' : '') : '';
  ready = state.status === 'ready';
  selectedWorkspace = Boolean(state.root);
  window.setUpdateWorkspace?.(state.root || '', state.check_latest);
  $('workspace').textContent = state.workspaceName || state.root || 'Choose an installed workspace to begin.';
  $('workspace').title = state.root || '';
  $('theme').value = state.theme || 'system';
  applyTheme();
  $('choose').textContent = 'Workspaces…';
  $('new-workspace').hidden = false;
  const describe = value => value.inventory_error || (value.versions || []).map(x => `${x.name} ${x.version}`).join(' · ');
  $('versions').textContent = selectedWorkspace && !ready ? `Workspace status: ${state.status}. Open Manage software for recovery.` : describe(state);
  if (ready && window.assistant.inventory) {
    $('versions').textContent = 'Reading installed versions…';
    window.assistant.inventory(state.root).then(value => {
      if (value && id === refreshId) $('versions').textContent = describe(value);
    }).catch(() => {
      if (id === refreshId) $('versions').textContent = 'Versions unavailable. Open Manage software to retry.';
    });
  }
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
    button.onclick = () => perform('Opening JupyterLab and the study notebook…', () => window.assistant.openStudy(item.name));
    const row = document.createElement('div');
    row.className = 'study-row';
    row.append(button);
    $('studies').append(row);
  }
  const empty = !state.studies?.length;
  $('demo-card').hidden = !empty;
  $('demo-software').hidden = !ready || exampleMode !== 'nmr';
  if (empty) $('studies').textContent = ready ? 'No studies yet.' : 'Choose or create a workspace to start a study.';
  controls();
}

$('choose').onclick = () => {controls();$('workspace-choice').showModal();};
$('cancel-workspace-choice').onclick = () => $('workspace-choice').close();
$('choose-existing-workspace').onclick = () => {
  $('workspace-choice').close();
  return perform('Reading workspace…', async () => {
    try { return (await window.assistant.chooseWorkspace())?.message; }
    finally { await refresh(); }
  });
};
$('refresh').onclick = () => perform('Refreshing…', refresh);
$('manage').onclick = () => window.openWorkspaceSettings();
$('new-workspace').onclick = () => {$('workspace-choice').close();return window.openNewWorkspace();};
$('copy-workspace').onclick = () => {$('workspace-choice').close();return window.openNewWorkspace('current');};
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
  button.onclick = () => {
    if (button.id==='gallery-start' && ready) return openGallery();
    if ($('gallery-picker')?.open) $('gallery-picker').close();
    return perform('', () => window.assistant.openResource(button.dataset.resource));
  };
}
let resourceReturnFocus;
let resourceFromSettings = false;
let suspendedResourceDialog;
let resourceImportable = false;
let galleryDraftId;
let pendingImport;
window.suspendHomeDialog = () => {
  const dialog = document.querySelector('dialog[open]:not(#progress-window)');
  if (!dialog) return;
  resourceReturnFocus = document.activeElement;
  suspendedResourceDialog = dialog;
  dialog.close();
};
window.resumeHomeDialog = () => {
  if (suspendedResourceDialog && !suspendedResourceDialog.open) suspendedResourceDialog.showModal();
  resourceReturnFocus?.focus();
  resourceReturnFocus = undefined;
  suspendedResourceDialog = undefined;
};
window.resumeGallerySetup = () => window.assistant.resourceAction('resume-gallery');
window.assistant.onResourceView?.((state, resumeDialog) => {
  const screen = $('resource-screen');
  if (state && screen.hidden) {
    resourceFromSettings = !state.fromWorkspaceSetup && !$('settings-screen').hidden;
    if (!suspendedResourceDialog) resourceReturnFocus = document.activeElement;
    window.suspendHomeDialog();
  }
  const opening = Boolean(state && screen.hidden);
  screen.hidden = !state;
  document.body.classList.toggle('resource-open', Boolean(state));
  if (state) {
    if (state.fromWorkspaceSetup) window.showWorkspaceHome?.();
    $('resource-home').textContent = resourceFromSettings ? 'Back to settings' : 'Back to Assistant';
    $('resource-title').textContent = state.title;
    resourceBackAvailable = state.back;
    $('resource-message').textContent = state.message || (
      state.canImport ? (suspendedResourceDialog
        ? 'Return to the study form and finish or cancel it before starting another import.'
        : !ready ? 'Choose or create a workspace to import.' : '') : ''
    );
    $('resource-back').disabled = busy || !resourceBackAvailable;
    resourceImportable = state.canImport;
    $('resource-import').hidden = !resourceImportable;
    $('resource-import').disabled = busy || resourceImporting || Boolean(suspendedResourceDialog);
    $('resource-import').title = ready ? 'Prepare an editable study from this notebook' : 'Create or choose a workspace first';
    if (opening) $('resource-home').focus();
  } else {
    if (pendingImport) {
      const prepared = pendingImport;
      pendingImport = undefined;
      showStudyDialog('Import gallery notebook', 'gallery');
      galleryDraftId = prepared.id;
      controls();
      $('title').value = prepared.title.slice(0, 160);
      $('title').focus();
      resourceReturnFocus = undefined;
      suspendedResourceDialog = undefined;
    } else if (resumeDialog || !suspendedResourceDialog) {
      window.resumeHomeDialog();
    }
  }
});
for (const button of document.querySelectorAll('[data-resource-action]')) {
  button.onclick = async () => {
    try {
      const action = button.dataset.resourceAction;
      await window.assistant.resourceAction(
        action === 'back-to-assistant' && resourceFromSettings ? 'back-to-settings' : action,
      );
    } catch (error) {
        $('resource-message').textContent = error.message;
    }
  };
}

const studyDialog = $('study-dialog');
function showStudyDialog(title, mode) {
  galleryDraftId = undefined;
  $('study-dialog-heading').textContent = title;
  $('gallery-import-note').hidden = mode !== 'gallery';
  $('new-study').dataset.mode = mode;
  $('title').value = mode === 'demo' ? 'Example FTIR study' : mode === 'nmr' ? 'Example 1D NMR study' : '';
  $('study-options').hidden = mode !== 'blank';
  $('study-options').open = false;
  $('study-language').value = 'en';
  $('study-data-dir').value = '';
  $('study-link-data').checked = true;
  $('study-link-data').disabled = true;
  $('study-open-after').checked = true;
  $('study-error').textContent = '';
  studyDialog.showModal();
}
$('start-study').onclick = () => showStudyDialog('New study', 'blank');
$('resource-import').onclick = async () => {
  if (!resourceImportable || busy || resourceImporting || suspendedResourceDialog) return;
  resourceImporting = true;
  controls();
  try {
    $('resource-message').textContent = 'Preparing notebook…';
    const result = await window.assistant.prepareGalleryImport();
    if (result.action === 'create') {
      await window.assistant.resourceAction('home');
      await window.openNewWorkspace();
      return;
    }
    if (result.action === 'cancelled') {
      $('resource-message').textContent = ready ? '' : 'Choose or create a workspace to import.';
      return;
    }
    if (result.action === 'unready') {
      $('resource-message').textContent = 'The chosen workspace is not ready. Choose another workspace or create one.';
      return;
    }
    pendingImport = result;
    await window.assistant.resourceAction('home');
  } catch (error) {
    pendingImport = undefined;
    $('resource-message').textContent = error.message;
  } finally {
    resourceImporting = false;
    controls();
  }
};
function cancelStudy() {
  const draftId = galleryDraftId;
  galleryDraftId = undefined;
  studyDialog.close();
  if (draftId) return perform('', () => window.assistant.resourceAction('cancel-gallery-draft', draftId));
}
$('cancel-study').onclick = cancelStudy;
$('choose-study-data').onclick = async () => {
  try {
    const folder = await window.assistant.pickFolder('study-data');
    if (folder) { $('study-data-dir').value = folder; $('study-link-data').disabled = false; }
  } catch (error) { $('study-error').textContent = error.message; }
};
$('clear-study-data').onclick = () => {
  $('study-data-dir').value = '';
  $('study-link-data').disabled = true;
};
studyDialog.addEventListener('cancel', event => {
  event.preventDefault();
  if (!busy) void cancelStudy();
});
$('new-study').onsubmit = event => {
  event.preventDefault();
  const mode = event.currentTarget.dataset.mode;
  $('study-error').textContent = '';
  const options = mode === 'blank' ? {
    language: $('study-language').value, data_dir: $('study-data-dir').value || undefined,
    link_data: $('study-link-data').checked, open_after: $('study-open-after').checked,
  } : {};
  perform(options.open_after === false ? 'Creating study…' : 'Creating study and opening JupyterLab…', async () => {
    let result;
    try {
      result = await window.assistant.createStudy(
        $('title').value, mode === 'nmr' ? 'nmr' : mode === 'demo', mode === 'gallery' ? galleryDraftId : undefined,
        options,
      );
    } catch (error) {
      $('study-error').textContent = error.message;
      throw error;
    }
    studyDialog.close();
    await refresh();
    refreshRequested = false;
    if (result.openError) throw Error(`Study created, but JupyterLab could not open it. ${result.openError}`);
    return result.message ? `Study created. ${result.message}` : '';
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
function showDemo(nmr) {
  return perform('Loading example…', async () => {
    if (!nmr) examples ??= await window.assistant.examples();
    exampleMode = nmr ? 'nmr' : 'demo';
    $('demo-heading').textContent = nmr ? 'Example 1D NMR study' : 'Example FTIR study';
    $('demo-description').textContent = nmr
      ? 'Transform a synthetic proton FID, adjust the phase interactively and use Help & results to spot a misleading legend.'
      : 'Preview the first of 12 synthetic FTIR spectra.';
    $('demo-instructions').textContent = nmr
      ? 'The study includes its own data. To run it, install the NMR plugin in Settings → Software. Choose RC for both SpectroChemPy and NMR.'
      : 'Follow the notebook to compare two and three PCA components. All sample data are included.';
    $('demo-spectrum').hidden = nmr;
    $('demo-software').hidden = !nmr || !ready;
    $('demo-dialog').showModal();
    if (!nmr) drawSpectrum(examples.spectrum);
  });
}
$('open-demo').onclick = $('help-demo').onclick = () => showDemo(false);
$('help-nmr').onclick = () => showDemo(true);
$('demo-software').onclick = () => window.openWorkspaceSettings('software');
$('close-demo').onclick = () => $('demo-dialog').close();
$('demo-create-workspace').onclick = () => {
  window.suspendHomeDialog();
  return window.openNewWorkspace();
};
$('demo-choose-workspace').onclick = async () => {
  $('demo-dialog').close();
  await $('choose-existing-workspace').onclick();
  await showDemo(exampleMode === 'nmr');
};
$('copy-demo').onclick = () => {
  $('demo-dialog').close();
  showStudyDialog('Copy the example study', exampleMode);
};
function requestRefresh(preserveMessage = false) {
  if (busy) {refreshRequested = true; return;}
  const message = preserveMessage ? $('status').textContent : '';
  return perform('Refreshing…', async () => {await refresh(); await window.refreshWorkspaceSettings?.();return message;});
}
window.assistant.onHome(() => {window.showWorkspaceHome?.(); requestRefresh();});
window.assistant.onRefresh?.(requestRefresh);
void perform('Reading workspace…', refresh)
  .finally(() => window.assistant.homeReady?.());

function openGallery() {
  const picker=$('gallery-picker'), input=$('gallery-query'), list=$('gallery-results');
  const detail=$('gallery-detail'), choose=$('gallery-choose');
  input.value='';
  list.replaceChildren();
  detail.textContent='Loading the latest SpectroChemPy gallery…';
  input.oninput=list.onchange=choose.onclick=null;
  picker.showModal();
  input.focus();
  return perform('Loading gallery…',async()=>{
    try {
      const {examples,revision,notice}=await window.assistant.galleryIndex();
      if (!picker.open) return;
      const selected=()=>examples.find(item=>item.id===list.value);
      list.onchange=()=>{
        const item=selected();
        const details=item?[item.summary,item.tags]:['No matching examples.'];
        detail.textContent=[notice,...details].filter(Boolean).join('\n');
        choose.disabled=!item;
      };
      input.oninput=()=>{
        const terms=input.value.toLowerCase().trim().split(/\s+/);
        list.replaceChildren();
        for (const item of examples) {
          const text=[item.title,item.tags,item.summary].join(' ').toLowerCase();
          if (terms.every(term=>text.includes(term))) list.append(new Option(item.title,item.id));
        }
        list.selectedIndex=0;
        list.onchange();
      };
      input.oninput();
      choose.onclick=()=>{
        const item=selected();
        if (!item) return;
        picker.close();
        return perform('Downloading notebook…',async()=>{
          const draft=await window.assistant.galleryExample({revision,id:item.id});
          showStudyDialog('Import gallery notebook','gallery');
          galleryDraftId=draft.id;
          $('title').value=draft.title;
          $('title').focus();
        });
      };
    } catch {
      detail.textContent='Gallery unavailable. Open documentation or try again later.';
    }
  }).finally(()=>{choose.disabled=!list.value;});
}
