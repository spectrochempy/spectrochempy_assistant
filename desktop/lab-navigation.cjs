// Fixed same-origin main-frame links, without shell or arbitrary command access.
function desktopDestination(source, destination, origin) {
  try {
    const from = new URL(source), to = new URL(destination);
    if (from.origin !== origin || to.origin !== origin || to.username || to.password || to.search || to.hash) return null;
    if (!/^\/lab(?:\/|$)/.test(from.pathname)) return null;
    return ({'/scpy-assistant/desktop/home':'home', '/scpy-assistant/desktop/ai-settings':'agents', '/scpy-assistant/desktop/external-agents':'agents'})[to.pathname] || null;
  } catch { return null; }
}
const registeredSessions = new WeakSet();
function installDesktopNavigation(contents, origin, visit) {
  // LabViews for a workspace share a partition, even after a view is closed.
  const {session} = contents;
  if (!registeredSessions.has(session)) {
    session.registerPreloadScript({type:'frame', filePath:require.resolve('./lab-home-preload.cjs')});
    registeredSessions.add(session);
  }
  contents.ipc.on('scpy:lab-home', event => {
    if (!event.senderFrame || event.senderFrame !== contents.mainFrame) return;
    if (desktopDestination(event.senderFrame.url, origin + '/scpy-assistant/desktop/home', origin) === 'home') {
      visit('home');
    }
  });
  // Keep the fixed URL route for older workspace extensions.

  contents.prependListener('will-navigate', (event, url) => {
    const destination = desktopDestination(contents.getURL(), event.url || url, origin);
    if (!destination) return;
    event.preventDefault();
    visit(destination);
  });
}
module.exports = {desktopDestination, installDesktopNavigation};
