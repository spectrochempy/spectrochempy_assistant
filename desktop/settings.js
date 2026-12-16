(() => {
  const element = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
  };
  let overview;
  let currentPanel = 'software';
  let preferenceState;
  let preferenceRoot;
  let template;
  const scientificRows = new Map();
  const rpc = (action, values) => window.assistant.settings(action, values);
  function updateControls() { controls(); }
  window.updateSettingsControls = (working, available, selected) => {
    for (const control of document.querySelectorAll('#settings-screen input, #settings-screen select, #settings-screen textarea, #settings-screen button')) {
      control.disabled = working || control.dataset.available === 'false' || control.dataset.locked === 'true' || (control.dataset.ready === 'true' && !available);
    }
    $('restore-software').disabled = working || !$('restore-point').value || !selected;
    $('uninstall-workspace').disabled = working || !selected || overview?.status === 'uninstalled';
    $('apply-scientific').disabled = working || !available || ![...scientificRows.values()].some(row=>row.checked.checked);
    $('install-plugins').disabled = working || !available || !$('other-plugins').value.trim();
    $('copy-connection').disabled = working || !available;
    $('settings-back').disabled = working;
    $('installation-template').querySelector('[value="current"]').disabled = !available;
    $('install-workspace').disabled = working || ($('installation-template').value === 'current' && (!available || !template || template.errors.length > 0));
    if ($('installation-template').value === 'current') {
      for (const id of ['installation-channel','installation-version','installation-source','choose-installation-source','installation-ref']) $(id).disabled = true;
    }
    for (const button of document.querySelectorAll('#settings-nav button')) button.disabled = working || (!selected && !['workspace','updates'].includes(button.dataset.panel));
  };
  function screen(settings) {
    document.body.classList.toggle('settings-open',settings);
    $('home-screen').hidden = settings;
    $('settings-back').hidden = !settings;
    $('settings-screen').hidden = !settings;
  }
  function channelFields() {
    const value = $('installation-channel').value;
    for (const [id, enabled] of [['installation-version',value==='pinned'],['installation-source',value==='source'],['choose-installation-source',value==='source'],['installation-ref',value==='github']]) {
      $(id).dataset.locked = String(!enabled);
      if ($(id).tagName === 'INPUT') $(id).required = enabled;
    }
    updateControls();
  }
  let sourceRequest = 0;
  async function showDevSources(root) {
    const panel = $('dev-sources');
    const request = ++sourceRequest;
    panel.hidden = true;
    panel.replaceChildren();
    if (!root || !window.assistant.devSources) return;
    try {
      const sources = await window.assistant.devSources(root);
      if (request !== sourceRequest || overview?.root !== root || !sources.length) return;
      for (const source of sources) {
        const row = element('div');
        row.title = source.src;
        row.append(element('strong', source.name));
        if (source.missing) {
          row.append(element('span', 'Local source missing', 'changed'));
        } else {
          row.append(element('span', 'Local'));
          if (source.commit) {
            row.append(element('code', source.branch), element('code', source.commit, 'muted'));
            if (source.modified) row.append(element('span', 'Local changes', 'changed'));
          } else row.append(element('span', 'Git details unavailable', 'muted'));
        }
        panel.append(row);
      }
      panel.append(element('div', 'New Dev kernels use these sources. The channels below update the installed workspace packages.', 'muted'));
    } catch {
      if (request !== sourceRequest || overview?.root !== root) return;
      panel.textContent = 'Could not read the Dev kernel configuration.';
    }
    panel.hidden = false;
  }
  function showPanel(name, load = operation => perform('Reading preferences…', operation)) {
    currentPanel = name;
    if (name === 'software') void showDevSources(overview?.root);
    for (const panel of document.querySelectorAll('.settings-panel')) panel.hidden = panel.id !== 'panel-' + name;
    for (const button of document.querySelectorAll('#settings-nav button')) {
      if (button.dataset.panel === name) button.setAttribute('aria-current','page'); else button.removeAttribute('aria-current');
    }
    if (name === 'preferences' && preferenceRoot !== overview?.root) {
      return load(loadPreferences);
    }
    if (name === 'updates') void window.refreshUpdates?.();
  }
  const actionButton = (text, callback, available=true) => {
    const button = element('button',text);
    button.type = 'button'; button.title = text;
    button.dataset.available = String(available); button.dataset.ready = 'true';
    button.onclick = callback;
    return button;
  };
  async function loadPreferences() {
    const result = await rpc('preferences');
    preferenceState = result; preferenceRoot = overview.root;
    $('preferences-title').textContent = result.devKernel ? 'SpectroChemPy preferences · Dev kernel' : 'SpectroChemPy preferences';
    $('preference-datadir').value = result.datadir;
    const picker = $('preference-delimiter');
    for (const legacy of picker.querySelectorAll('[data-legacy]')) legacy.remove();
    if (![...picker.options].some(option=>option.value===result.csv_delimiter)) {
      const option = element('option','Current separator'); option.value=result.csv_delimiter; option.dataset.legacy='true'; picker.append(option);
    }
    picker.value = result.csv_delimiter;
    $('notebook-open').value = result.notebookOpen || 'ask';
    $('preference-errors').hidden = !result.traceback_mode;
    $('preference-traceback').value = result.traceback_mode || 'auto';
    return '';
  }
  function choices() {
    const result = {};
    for (const [name,row] of scientificRows) if (row.checked.checked) {
      result[name] = {channel:row.channel.value, ...(row.channel.value === 'pinned' ? {version:row.pin.value.trim()} : {})};
    }
    return result;
  }
  function scientificTable() {
    scientificRows.clear(); $('scientific-rows').replaceChildren();
    const installed = new Map(overview.inventory.packages.map(item=>[item.name.toLowerCase().replaceAll('_','-'),item.version]));
    for (const [name,info] of Object.entries(overview.sources)) {
      const row = element('tr'); const title = element('td'); const label = element('label',undefined,'check');
      const checked=element('input'); checked.type='checkbox'; checked.setAttribute('aria-label','Change '+info.title);
      label.append(checked,document.createTextNode(info.title)); title.append(label); row.append(title);
      const newNmr = name==='spectrochempy-nmr' && !installed.has(name) && !overview.inventory_error;
      const policy = overview.policies[name] || {channel:newNmr?'rc':'stable'};
      row.append(element('td',(installed.get(name)||(overview.inventory_error?'Unavailable':'Not installed'))+(policy.revision?' @ '+policy.revision.slice(0,10):'')));
      const channel=element('select'); channel.setAttribute('aria-label',info.title+' channel');
      for(const [value,text] of [['stable','Stable'],['rc','RC'],['latest','Latest (master)'],['pinned','Pinned']]) {const option=element('option',text);option.value=value;channel.append(option);}
      channel.value=policy.channel;
      const cell=element('td');cell.append(channel);row.append(cell);
      const pin=element('input');pin.type='text';pin.value=policy.version||installed.get(name)||'';pin.setAttribute('aria-label',info.title+' pinned version');pin.dataset.locked=String(channel.value!=='pinned');
      const exact=element('td');exact.append(pin);row.append(exact);
      const available=element('td','Not checked');row.append(available);
      channel.onchange=()=>{checked.checked=true;pin.dataset.locked=String(channel.value!=='pinned');available.textContent='Checked when applying';updateControls();};
      checked.onchange=updateControls;
      pin.oninput=()=>{checked.checked=true;updateControls();};
      scientificRows.set(name,{checked,channel,pin,available});$('scientific-rows').append(row);
    }
    $('automatic-latest').checked = overview.automatic;
    $('inventory-warning').textContent = overview.inventory_error || '';
  }
  function maintenanceRow(item, kind) {
    const row=element('div',undefined,'agent-row');row.append(element('h3',item.name||item.id),element('p',item.version||'Installed','muted'));
    if(item.dependents?.length) row.append(element('p','Used by: '+item.dependents.join(', '),'muted'));
    const actions=element('div',undefined,'actions');
    actions.append(actionButton('Update…',()=>perform('Preparing extension update…',()=>window.updateInstalledExtension(item,kind,window.assistant,applyChange))));
    actions.append(actionButton('Remove…',()=>change('extension',{kind,component:item.id,action:'uninstall'})));
    row.append(actions);return row;
  }
  function render() {
    $('settings-root').textContent=overview.root;
    $('workspace-state').textContent='Workspace status: '+overview.status;
    scientificTable();
    if (currentPanel === 'software' && !$('settings-screen').hidden) void showDevSources(overview.root);
    $('installed-plugins').replaceChildren(...overview.inventory.plugins.map(item=>maintenanceRow(item,'plugins')));
    const snapshots=$('restore-point');snapshots.replaceChildren();
    if(!overview.snapshots.length) {const option=element('option','No software restore points yet');option.value='';snapshots.append(option);}
    for(const item of overview.snapshots) {const option=element('option',item.created.slice(0,19)+' UTC · '+item.label);option.value=item.id;snapshots.append(option);}
    updateControls();

  }
  async function loadOverview() {overview=await rpc('overview');render();}
  async function applyChange(action,values) {
    const result=await rpc(action,values);
    if(result.cancelled) return result.message;
    await refresh(); await loadOverview();
    await window.refreshUpdates?.();
    return result.message || 'Workspace operation completed.';
  }
  async function change(action,values) {
    const labels = {
      scientific:'Updating scientific software…', plugins:'Installing plugins…',
      restore:'Restoring workspace software…', uninstall:'Removing workspace software…',
      extension:'Removing extension…',
    };
    return perform(labels[action] || 'Preparing workspace changes…',()=>applyChange(action,values));
  }
  window.openWorkspaceSettings = async (panel, workspace, deadline = Infinity) => {
    let opened = false;
    await perform('Reading workspace settings…',async()=>{
      if (selectedWorkspace && (!workspace || overview?.root !== workspace)) await loadOverview();
      else if (!selectedWorkspace) $('settings-root').textContent = 'No workspace selected';
      if (Date.now() >= deadline || (workspace && overview?.root !== workspace)) return '';
      await showPanel(['agents','updates','software','preferences'].includes(panel) ? panel : currentPanel==='preferences'?'software':currentPanel,
        operation => operation());
      if (Date.now() >= deadline) return '';
      window.suspendHomeDialog?.();
      void refreshAgentConnection().catch(() => {});
      screen(true);
      opened = true;
      return '';
    });
    return opened;
  };
  async function loadTemplate() {
    template = undefined;
    $('template-error').textContent = '';
    $('template-summary').replaceChildren();
    updateControls();
    const result = await rpc('workspace-template');
    template = result;
    $('template-source').textContent = 'Source: '+result.root;
    $('template-summary').replaceChildren(...result.summary.map(text=>element('li',text)));
    $('template-error').textContent = result.errors.join(' ');
    updateControls();
  }
  function templateVisibility() {
    const inherited = $('installation-template').value === 'current';
    $('template-preview').hidden = !inherited;
    $('manual-source-fields').hidden = inherited;
    for (const id of ['installation-channel','installation-version','installation-source','installation-ref']) $(id).required = !inherited && $(id).dataset.locked === 'false';
    channelFields();
  }
  async function prepareNewWorkspace(mode = 'defaults') {
    if (selectedWorkspace) await loadOverview();
    else $('settings-root').textContent = 'Create a separate workspace';
    $('installation-template').value = mode;
    void refreshAgentConnection().catch(() => {});
    screen(true);showPanel('workspace');$('install-workspace-details').open=true;channelFields();
    templateVisibility();
    if (mode === 'current') await loadTemplate();
  }
  window.openNewWorkspace = (mode = 'defaults') => busy ? prepareNewWorkspace(mode) : perform('Preparing a new workspace…',()=>prepareNewWorkspace(mode));
  window.showWorkspaceHome=()=>{screen(false);window.resumeHomeDialog?.();};
  window.refreshWorkspaceSettings=async()=>{if(!$('settings-screen').hidden) await loadOverview();};
  $('settings-back').onclick=()=>perform('',()=>window.assistant.resourceAction('settings-home'));
  for(const button of document.querySelectorAll('#settings-nav button')) button.onclick=()=>showPanel(button.dataset.panel);
  $('check-versions').onclick=()=>perform('Checking published versions and official master commits…',async()=>{
    const selected=choices();const status=await rpc('check-updates',{selections:Object.keys(selected).length?selected:null});
    for(const item of status.components||[]) {
      const row=scientificRows.get(item.package);if(row) row.available.textContent=item.error||item.available||item.revision?.slice(0,10)||'Unavailable';
    }
    return 'Version check completed. No software changed.';
  });
  $('apply-scientific').onclick=()=>change('scientific',{selections:choices(),automatic:$('automatic-latest').checked});
  $('save-automatic').onclick=()=>perform('Saving update preference…',async()=>(await rpc('automatic',{enabled:$('automatic-latest').checked})).message);
  const addPlugin=value=>{if(value)$('other-plugins').value+=($('other-plugins').value?'\n':'')+value;};
  $('plugin-wheel').onclick=()=>perform('Choosing a wheel…',async()=>{addPlugin(await window.assistant.pickPlugin());return '';});
  $('plugin-folder').onclick=()=>perform('Choosing plugin sources…',async()=>{addPlugin(await window.assistant.pickFolder('plugin'));return '';});
  $('other-plugins').oninput=updateControls;
  $('install-plugins').onclick=()=>change('plugins',{external:$('other-plugins').value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean)});
  $('preferences-form').onsubmit=event=>{event.preventDefault();perform('Validating and saving preferences…',async()=>{
    if(!preferenceState) throw Error('Read this workspace’s preferences before saving.');
    const values = {datadir:$('preference-datadir').value, csv_delimiter:$('preference-delimiter').value};
    if (preferenceState.traceback_mode) values.traceback_mode = $('preference-traceback').value;
    preferenceState=await rpc('preferences-save',{values,revision:preferenceState.revision,notebookOpen:$('notebook-open').value});
    return 'Preferences saved for new kernels. Existing studies and running kernels were kept.';
  });};
  $('cancel-preferences').onclick=()=>perform('Reloading saved preferences…',loadPreferences);
  $('browse-datadir').onclick=()=>perform('Choosing data folder…',async()=>{const folder=await window.assistant.pickFolder('data');if(folder)$('preference-datadir').value=folder;return '';});
  $('restore-software').onclick=()=>change('restore',{id:$('restore-point').value});
  $('refresh-settings').onclick=()=>perform('Reading restore points…',async()=>{await loadOverview();return '';});
  const mcpHelp = {
    codex: 'Add the copied TOML section to your Codex config.toml.',
    claude: 'Merge the copied server entry into mcpServers in ~/.claude.json or the project’s .mcp.json.',
    opencode: 'Merge the copied entry into mcp in your opencode.json or opencode.jsonc.',
    'opencode-v2': 'Merge the copied entry into mcp.servers in your opencode.json or opencode.jsonc.',
    vibe: 'Add the copied TOML table to your Vibe config.toml.',
    other: 'Use the copied name, command, arguments and environment in your client’s local stdio server settings.',
  };
  const mcpClient = $('external-mcp-client');
  const showMcpHelp = () => {$('external-mcp-help').textContent = mcpHelp[mcpClient.value];};
  mcpClient.onchange = showMcpHelp;
  showMcpHelp();
  async function refreshAgentConnection() {
    const enabled = await window.assistant.agentStatus();
    $('disable-external-mcp').hidden = !enabled;
    $('copy-external-mcp').textContent = enabled ? 'Copy configuration' : 'Enable and copy configuration';
    const grants = await window.assistant.agentPermissions();
    if (grants.configLimit) {
      $('external-mcp-intro').textContent = grants.configLimit;
      mcpClient.hidden = true;
      document.querySelector('label[for="external-mcp-client"]').hidden = true;
      $('copy-external-mcp').hidden = true;
      $('external-mcp-help').hidden = true;
    }
    $('external-mcp-permissions').hidden = !grants.available;
    for (const permission of ['edit', 'execute']) {
      const control = $('external-mcp-' + permission);
      control.checked = grants[permission] === true;
    }
  }
  $('copy-external-mcp').onclick = () => perform('Preparing local MCP connection…', async () => {
    const result = await window.assistant.copyAgentConfig(mcpClient.value);
    await refreshAgentConnection();
    return result;
  });
  $('disable-external-mcp').onclick = () => perform('Disabling external connection…', async () => {
    const result = await window.assistant.disableAgentConnection();
    await refreshAgentConnection();
    return result;
  });
  for (const permission of ['edit', 'execute']) {
    const control = $('external-mcp-' + permission);
    control.onchange = () => perform('', async () => {
      try { await window.assistant.setAgentPermission(permission, control.checked); }
      finally { await refreshAgentConnection(); }
    });
  }
  void refreshAgentConnection().catch(() => {});
  $('copy-connection').onclick=()=>perform('Copying private local connection…',()=>window.assistant.copyConnection());
  $('uninstall-workspace').onclick=()=>change('uninstall',{});
  $('choose-installation-folder').onclick=()=>perform('Choosing a destination…',async()=>{const folder=await window.assistant.pickFolder('workspace');if(folder)$('installation-folder').value=folder;return '';});
  $('choose-installation-source').onclick=()=>perform('Choosing source folder…',async()=>{const folder=await window.assistant.pickFolder('source');if(folder)$('installation-source').value=folder;return '';});
  $('installation-channel').onchange=channelFields;
  $('installation-template').onchange=()=>perform('Reading workspace configuration…',async()=>{templateVisibility();if($('installation-template').value === 'current')await loadTemplate();return '';});
  $('refresh-template').onclick=()=>perform('Refreshing source configuration…',loadTemplate);
  $('workspace-install-form').onsubmit=event=>{event.preventDefault();perform('Installing a private scientific workspace…',async()=>{
    const inherited=$('installation-template').value === 'current';
    if(inherited && (!template || template.errors.length))throw Error('Refresh and review the current configuration before installing.');
    const result=await rpc('install',{use_current_config:inherited,template_revision:inherited?template.revision:undefined,channel:$('installation-channel').value,version:$('installation-version').value.trim(),source:$('installation-source').value.trim(),ref:$('installation-ref').value.trim(),shortcut:$('installation-shortcut').checked});
    await refresh();
    if (await window.resumeGallerySetup?.()) {screen(false);return '';}
    await loadOverview();screen(true);showPanel('software');return 'Workspace installed at '+result.root+'. Manage optional scientific plugins here.';
  });};
  window.assistant.onSettings(panel=>window.openWorkspaceSettings(panel));
  window.assistant.onProgress(text=>{
    window.operationProgress?.append(text);
    $('operation-log').hidden=false;
    const output=$('operation-output');output.textContent=(output.textContent+'\n'+text).slice(-60000);output.scrollTop=output.scrollHeight;
    $('status').textContent=text.split('\n').filter(Boolean).at(-1)||'Working…';
  });
  channelFields();
})();
