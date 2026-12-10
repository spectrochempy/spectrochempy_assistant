function checkpointFromURL(value, port) {
  const url = new URL(value);
  const checkpoint = url.searchParams.get('checkpoint');
  if (url.protocol !== 'http:' || url.hostname !== '127.0.0.1' || url.username || url.password || Number(url.port) !== port ||
      url.pathname !== '/scpy-installer-save/restarting' || !/^[A-Za-z0-9_-]{32}$/.test(checkpoint || '')) {
    throw new Error('The saved browser recovery receipt was not confirmed. Desktop remains open.');
  }
  return checkpoint;
}

module.exports = { checkpointFromURL };
