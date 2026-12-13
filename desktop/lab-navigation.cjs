// Fixed same-origin main-frame links, without shell or arbitrary command access.
function desktopDestination(source, destination, origin) {
  try {
    const from = new URL(source), to = new URL(destination);
    if (from.origin !== origin || to.origin !== origin || to.username || to.password || to.search || to.hash) return null;
    if (!/^\/lab(?:\/|$)/.test(from.pathname)) return null;
    return ({'/scpy-assistant/desktop/home':'home', '/scpy-assistant/desktop/ai-settings':'agents', '/scpy-assistant/desktop/external-agents':'agents'})[to.pathname] || null;
  } catch { return null; }
}
function installDesktopNavigation(contents, origin, visit) {
  contents.prependListener('will-navigate', (event, url) => {
    const destination = desktopDestination(contents.getURL(), event.url || url, origin);
    if (!destination) return;
    event.preventDefault();
    visit(destination);
  });
}
module.exports = {desktopDestination, installDesktopNavigation};
