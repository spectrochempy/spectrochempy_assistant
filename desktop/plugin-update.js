// Shared picker-to-mutation boundary for installed plugin/connector updates.
(function expose() {
  async function updateInstalledExtension(item, kind, bridge, apply) {
    let source;
    if (kind === 'plugins' && ['wheel','direct','project'].includes(item.source)) {
      source = item.source === 'project' ? await bridge.pickFolder('plugin') : await bridge.pickPlugin();
      if (!source) return 'Plugin update cancelled. No software changes applied.';
    }
    return apply('extension', {kind,component:item.id,action:'update',...(source ? {source} : {})});
  }
  if (typeof module !== 'undefined' && module.exports) module.exports = {updateInstalledExtension};
  else window.updateInstalledExtension = updateInstalledExtension;
})();
