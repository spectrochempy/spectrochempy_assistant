function updateCenter({application,preferences,savePreferences,workspaceCheck,workspaceInstall,confirmInstall,stopWorkspaces,revealInstaller,openInstaller,quit}) {
  const workspaces = new Map();
  let checking;
  let activeOperation = false;
  function snapshot(root) {
    const app = application.snapshot();
    const workspace = root ? workspaces.get(root) : undefined;
    return {preferences:preferences(),application:app,workspace,root:root||'',checking:Boolean(checking),
      count:Number(Boolean(app.available))+Number((workspace?.components||[]).filter(row=>row.installed && row.needs_update && row.newer_available && !row.source_change && !row.error && row.channel !== 'pinned').length)};
  }
  async function check(root,latestOnly=false) {
    if (activeOperation) throw new Error('Wait for the requested update operation to finish.');
    if (checking) {await checking;return snapshot(root);}
    checking = Promise.allSettled([
      latestOnly ? undefined : application.check(preferences().prereleases),
      root ? workspaceCheck(root,latestOnly).then(result=>{
        if (latestOnly && !result.components) {
          workspaces.set(root,{...workspaces.get(root),deferred:true,message:result.message});
        } else {
          workspaces.set(root,{...result,checked:new Date().toISOString()});
        }
      }).catch(error=>{workspaces.set(root,{components:[],error:error.message,checked:new Date().toISOString()});}) : Promise.resolve(),
    ]);
    try {await checking;} finally {checking=undefined;}
    return snapshot(root);
  }
  async function execute(action,values={},root='') {
    if (!values || typeof values !== 'object' || Array.isArray(values)) throw new Error('Choose a supported update action.');
    if (action === 'snapshot') return snapshot(root);
    if (action === 'preferences') {
      if (typeof values.automatic !== 'boolean' || typeof values.prereleases !== 'boolean') throw new Error('Choose update notification preferences.');
      if (checking || activeOperation) throw new Error('Wait for the update check to finish.');
      if (preferences().prereleases !== values.prereleases) application.invalidate();
      savePreferences({automatic:values.automatic,prereleases:values.prereleases});
      return snapshot(root);
    }
    if (action === 'check') return check(root);
    if (action === 'latest') return check(root,true);
    if (checking || activeOperation) throw new Error('Wait for the update operation to finish.');
    activeOperation=true;
    try {
      if (action === 'download') {await application.download();return snapshot(root);}
      if (action === 'install-application') {
        const installer = await application.installer();
        if (installer.endsWith('.AppImage')) {
          revealInstaller(installer);
          return {...snapshot(root),message:'Keep the new AppImage in a permanent folder. Quit Assistant before opening it.'};
        }
        if (!await confirmInstall()) return {...snapshot(root),message:'Application installation cancelled. The verified download was kept.'};
        if (!await stopWorkspaces()) return {...snapshot(root),message:'Application installation cancelled. Resolve unsaved work before retrying.'};
        // Verify again after any save dialogs and only then hand off to the OS.
        if (installer !== await application.installer()) throw new Error('The downloaded installer changed.');
        const error = await openInstaller(installer);
        if (error) throw new Error('The system installer could not be opened. Assistant remains open; retry or use the downloaded installer.');
        quit();
        return {...snapshot(root),message:'Installer opened. Complete installation in the system window.'};
      }
      if (action === 'install-workspace') {
        if (!root || !Array.isArray(values.packages) || !values.packages.length || !values.packages.every(name=>typeof name === 'string')) throw new Error('Select workspace updates to install.');
        const rows = new Map((workspaces.get(root)?.components||[]).map(row=>[row.package,row]));
        const fresh = await workspaceCheck(root);
        workspaces.set(root,{...fresh,checked:new Date().toISOString()});
        const current = new Map((fresh.components||[]).map(row=>[row.package,row]));
        const selections={};
        for (const name of values.packages) {
          const row=rows.get(name);
          const now=current.get(name);
          if (!row?.installed || !row.needs_update || !row.newer_available || row.source_change || row.error || !['stable','rc','latest'].includes(row.channel) ||
              !now?.needs_update || !now.newer_available || now.source_change || now.error || now.channel !== row.channel || now.installed !== row.installed || now.available !== row.available || now.revision !== row.revision) throw new Error('Check this workspace again before selecting its updates. Its versions, source or channel may have changed.');
          selections[name]={channel:row.channel};
        }
        const expected={workspace_revision:fresh.workspace_revision,components:{}};
        for (const name of Object.keys(selections)) {
          const row=current.get(name);
          expected.components[name]={installed:row.installed,channel:row.channel,available:row.available,revision:row.revision ?? null};
        }
        const result=await workspaceInstall(selections,expected);
        if (!result.cancelled) workspaces.delete(root);
        return {...snapshot(root),message:result.message};
      }
      throw new Error('Choose a supported update action.');
    } finally {activeOperation=false;}
  }
  return {execute,invalidate:root=>workspaces.delete(root)};
}
module.exports={updateCenter};
