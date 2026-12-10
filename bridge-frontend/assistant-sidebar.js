export function installSidebarMode(app, registry, menu, palette) {
  const runningId = '@jupyterlab/running-extension:running-sessions';
  const browserId = '@jupyterlab/filebrowser-extension:default-file-browser';
  const compactClass = 'scpy-compact-sidebar';
  const relocatedClass = 'scpy-sessions-in-files';
  const node = app.shell.node;
  const moved = new Map();

  const moveSections = () => {
    const running = registry?.getSources().get(runningId)?.sidebar;
    const browser = registry?.getTargets().get(browserId)?.panel;
    if (!node.classList.contains(compactClass) || !running || !browser) return;
    for (const section of running.getSections()) {
      const widget = running.removeSectionById(section.id);
      if (widget) {
        browser.addSection(widget);
        moved.set(widget, {running, browser});
      }
    }
    node.classList.toggle(relocatedClass, !running.getSections().length);
  };

  const setCompact = compact => {
    node.classList.toggle(compactClass, compact);
    if (compact) {
      moveSections();
      app.shell.activateById('scpy-assistant-panel');
    } else {
      node.classList.remove(relocatedClass);
      for (const [widget, {running, browser}] of moved) {
        if (!widget.isDisposed && browser.sections.includes(widget)) {
          browser.removeSectionWidget(widget);
          running.reinsertSection(widget);
        }
      }
      moved.clear();
    }
  };

  const watchRunningSidebar = source => {
    // Defer removal until the native sidebar has finished publishing the section.
    source.sectionAdded.connect(() => queueMicrotask(moveSections));
  };
  const existing = registry?.getSources().get(runningId)?.sidebar;
  if (existing) watchRunningSidebar(existing);
  registry?.sourcePanelRegistered.connect((_, {id, sidebar}) => {
    if (id === runningId) {
      watchRunningSidebar(sidebar);
      moveSections();
    }
  });
  registry?.targetPanelRegistered.connect((_, {id}) => {
    if (id === browserId) moveSections();
  });
  app.shell.layoutModified.connect(() => {
    if (node.classList.contains(relocatedClass) &&
        [...app.shell.widgets('left')].some(widget => widget.id === 'jp-running-sessions' && widget.isVisible)) {
      // The native status bar and palette still activate their original widget.
      app.shell.activateById('filebrowser');
    }
  });

  const command = 'scpy-assistant:compact-sidebar';
  app.commands.addCommand(command, {
    label: 'Compact Assistant sidebar',
    isToggled: () => node.classList.contains(compactClass),
    execute: () => {
      setCompact(!node.classList.contains(compactClass));
      app.commands.notifyCommandChanged(command);
    },
  });
  menu?.viewMenu.addGroup([{command}], 90);
  palette.addItem({command, category: 'SpectroChemPy'});
  return () => {
    if (navigator.userAgent.split(' ').includes('SpectroChemPyAssistantDesktop/1')) {
      setCompact(true);
      app.commands.notifyCommandChanged(command);
    }
  };
}
