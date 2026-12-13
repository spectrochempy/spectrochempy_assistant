(() => {
  const u = id => document.getElementById(id);
  let state;
  let root = null;
  let checkLatest = false;
  const latestChecked = new Set();
  let checking = false;
  let preferencesDirty = false;
  const choices = new Map();
  const lastChecks = new Map();
  const period = 6*60*60*1000;
  function selected() {return [...choices].filter(([,input])=>input.checked).map(([name])=>name);}
  window.updateUpdateControls = working => {
    for (const id of ['updates-check','updates-save-preferences','updates-automatic','updates-prereleases']) u(id).disabled = working || checking;
    u('application-update-download').disabled = working || checking || !state?.application.canDownload || state?.application.downloaded;
    u('application-update-install').disabled = working || checking || !state?.application.downloaded;
    u('workspace-update-install').disabled = working || checking || !selected().length;
    for (const input of choices.values()) input.disabled = working || checking;
  };
  function render(value) {
    if (root !== null && value.root !== root) return;
    state = value; root=value.root;
    const app = state.application;
    u('updates-button').textContent = state.count ? `Updates available (${state.count})` : 'Updates';
    u('updates-button').dataset.available = String(Boolean(state.count));
    u('updates-button').title = state.count ? 'Review available updates; nothing is installed automatically by these checks.' : 'Review application and workspace software updates.';
    if (!preferencesDirty) {
      u('updates-automatic').checked = state.preferences.automatic;
      u('updates-prereleases').checked = state.preferences.prereleases;
    }
    u('updates-checked').textContent = checking ? 'Checking…' : app.checked ? 'Last check: '+new Date(app.checked).toLocaleString() : 'Not checked yet';
    u('application-update-version').textContent = `Installed: ${app.installed}`+(app.available ? ` → Available: ${app.available}` : '');
    if (app.appImage) u('application-update-install').textContent = 'Show AppImage in folder';
    u('application-update-status').textContent = app.error || app.unsupported || (app.downloaded && app.appImage ? 'AppImage verified. Show the file to keep it in a permanent folder.' : app.downloaded ? 'Download verified. Ready to open the system installer on request.' : app.available ? 'A new application version is available.' : app.checked ? 'No newer published application version found for the selected channel.' : 'Check GitHub for a published release. Private releases require an existing GitHub CLI sign-in.');
    u('workspace-update-root').textContent = root || 'Choose a workspace to check its software. Application updates remain available without one.';
    const ws=state.workspace;
    u('workspace-update-status').textContent = ws?.message || ws?.error || (ws?.checked ? 'Last check: '+new Date(ws.checked).toLocaleString() : root ? 'Not checked yet' : '');
    const old = new Set(selected()); choices.clear(); u('workspace-update-list').replaceChildren();
    for (const row of ws?.components || []) {
      const label=document.createElement('label'); label.className='check';
      const eligible=row.installed && row.needs_update && row.newer_available && !row.source_change && !row.error && ['stable','rc','latest'].includes(row.channel);
      if (eligible) {
        const input=document.createElement('input'); input.type='checkbox'; input.checked=old.has(row.package);input.onchange=()=>window.updateUpdateControls(busy);
        input.setAttribute('aria-label','Update '+row.title);label.append(input);choices.set(row.package,input);
      }
      const text=document.createElement('span');text.textContent=`${row.title}: ${row.installed || 'Not installed'} · ${row.channel}`+(row.error ? ' · '+row.status : eligible ? ' → '+row.available : row.channel==='pinned' ? ' · Pinned' : row.needs_update ? ' · Source change or older target: review in Software' : ' · Up to date');
      label.append(text);u('workspace-update-list').append(label);
    }
    if (ws?.components?.length === 0 && !ws.error) u('workspace-update-status').textContent += ' · No installed official scientific components found.';
    controls();
  }
  window.refreshUpdates = async () => {
    if (!window.assistant.updateStatus) return;
    try {render(await window.assistant.updateStatus(false));} catch {u('updates-checked').textContent='Update status unavailable. Try Check now.';}
  };
  window.setUpdateWorkspace = (value,latest=false) => {
    checkLatest = latest;
    if (root === value) return;
    root=value; choices.clear();
    void window.refreshUpdates();
    setTimeout(()=>void backgroundCheck(),2500);
  };
  async function check(background=false) {
    if (checking) return '';
    checking=true; if(state)render(state);else controls();
    try {
      const value=background ? await window.assistant.updateStatus(true) : await window.assistant.updates('check');
      render(value);if(!value.root || value.workspace?.checked)lastChecks.set(value.root,Date.now());
      return value.count ? 'Updates available. Review them before installing.' : 'Update check finished. Review any unavailable checks on this page.';
    } finally {checking=false;if(state)render(state);else controls();}
  }
  async function backgroundCheck() {
    if (busy || checking || !window.assistant.updateStatus) return;
    try {
      const value=await window.assistant.updateStatus(false);
      render(value);
      if (value.root !== root || busy || checking) return;
      if (!value.preferences.automatic) {
        if (!checkLatest || !root || latestChecked.has(root)) return;
        const selected = root;
        checking = true;
        try {
          const result = await window.assistant.updateStatus('latest');
          if (result.root === selected && (result.workspace?.checked || result.workspace?.deferred)) latestChecked.add(selected);
          render(result);
        } finally {checking=false;if(state)render(state);else controls();}
        return;
      }
      if (Date.now()-(lastChecks.get(value.root)||0)<period) return;
      await check(true);
    } catch { /* Quiet failures remain visible on the Updates page, never interrupt a study. */ }
  }
  u('updates-button').onclick=()=>window.openWorkspaceSettings('updates');
  for (const id of ['updates-automatic','updates-prereleases']) u(id).onchange=()=>{preferencesDirty=true;};
  u('updates-check').onclick=()=>perform('Checking application and workspace updates…',()=>check());
  u('updates-save-preferences').onclick=()=>perform('Saving update notification preferences…',async()=>{
    const value=await window.assistant.updates('preferences',{automatic:u('updates-automatic').checked,prereleases:u('updates-prereleases').checked});
    preferencesDirty=false;render(value);
    return 'Notification preferences saved. Use Check now after changing the application channel.';
  });
  u('application-update-download').onclick=()=>perform('Downloading and verifying the Assistant installer…',async()=>{
    render(await window.assistant.updates('download'));return state.application.appImage ? 'AppImage verified. Choose Show AppImage in folder.' : 'Installer verified. Choose Open installer and quit when ready.';
  });
  u('application-update-install').onclick=()=>perform(state.application.appImage ? 'Checking AppImage…' : 'Preparing safe application shutdown…',async()=>{
    const value=await window.assistant.updates('install-application');render(value);return value.message;
  });
  u('workspace-update-install').onclick=()=>perform('Preparing selected workspace updates…',async()=>{
    const value=await window.assistant.updates('install-workspace',{packages:selected()});render(value);
    await refresh();return value.message;
  });
  void window.refreshUpdates();
  setTimeout(()=>void backgroundCheck(),2000);
  setInterval(()=>void backgroundCheck(),60000);
})();
