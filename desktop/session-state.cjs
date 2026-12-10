function checkpointFromURL(value, port) {
  const url = new URL(value);
  const checkpoint = url.searchParams.get('checkpoint');
  if (url.protocol !== 'http:' || url.hostname !== '127.0.0.1' || url.username || url.password || Number(url.port) !== port ||
      url.pathname !== '/scpy-installer-save/restarting' || !/^[A-Za-z0-9_-]{32}$/.test(checkpoint || '')) {
    throw new Error('The saved browser recovery receipt was not confirmed. Desktop remains open.');
  }
  return checkpoint;
}

async function recoveryForOpen(root, state, backend, saveState, confirmMissing) {
  const key = state.recoveries[root];
  if (typeof key !== 'string' || !/^[A-Za-z0-9_-]{32}$/.test(key)) return {key:null};
  const status = await backend('recovery-state', root, ['--recovery', key]);
  if (status.status === 'pending') return {key};
  if (status.status === 'missing') {
    if (!await confirmMissing()) return {cancelled:true};
    // Keep the unavailable reference for diagnosis, without a draft/history copy.
    if (!state.unavailableRecoveries || typeof state.unavailableRecoveries !== 'object' || Array.isArray(state.unavailableRecoveries)) state.unavailableRecoveries = {};
    const previous = Array.isArray(state.unavailableRecoveries[root]) ? state.unavailableRecoveries[root] : [];
    state.unavailableRecoveries[root] = [...new Set([...previous,key])];
  } else if (status.status !== 'complete') throw new Error('Draft recovery state could not be confirmed. Desktop remains open.');
  delete state.recoveries[root];
  saveState();
  return {key:null};
}

module.exports = { checkpointFromURL, recoveryForOpen };
