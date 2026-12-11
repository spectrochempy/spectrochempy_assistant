export function installSidebarMode(app, registry, menu, palette) {
  const runningId = '@jupyterlab/running-extension:running-sessions';
  const browserId = '@jupyterlab/filebrowser-extension:default-file-browser';
  const compactClass = 'scpy-compact-sidebar';
  const relocatedClass = 'scpy-sessions-in-files';
  const node = app.shell.node;
  const moved = new Map();
  const prepared = new WeakSet();
  const describeLayouts = source => {
    for (const section of source.getSections()) {
      if (section.id === 'Workspaces' && section.widget.title) {
        section.widget.title.label = 'JupyterLab layout';
        section.widget.title.caption = 'Saved interface layout and open tabs; separate from the installed Assistant workspace.';
      }
    }
  };

  const moveSections = () => {
    const running = registry?.getSources().get(runningId)?.sidebar;
    const browser = registry?.getTargets().get(browserId)?.panel;
    if (running) describeLayouts(running);
    if (!node.classList.contains(compactClass) || !running || !browser) return;
    const existing = browser.sections || [];
    const initial = !prepared.has(browser);
    prepared.add(browser);
    if (initial && browser.accordionPanel) {
      for (const widget of existing) {
        if (widget.title?.label === 'Workspaces') {
          widget.title.label = 'JupyterLab layout';
          widget.title.caption = 'Saved interface layout and open tabs; separate from the installed Assistant workspace.';
        }
        browser.accordionPanel.collapse(browser.accordionPanel.widgets.indexOf(widget));
      }
    }
    for (const section of running.getSections()) {
      const widget = running.removeSectionById(section.id);
      if (widget) {
        const hidden = widget.isHidden;
        browser.addSection(widget);
        const accordion = browser.accordionPanel;
        if (accordion) {
          const listing = accordion.widgets.find(item => !browser.sections.includes(item));
          listing?.addClass('scpy-files-primary');
          accordion.collapse(accordion.widgets.indexOf(widget));
        }
        moved.set(widget, {running, browser, hidden});
      }
    }
    const accordion = browser.accordionPanel;
    accordion?.widgets.find(item => !browser.sections.includes(item))?.addClass('scpy-files-primary');
    node.classList.toggle(relocatedClass, !running.getSections().length);
  };

  const setCompact = compact => {
    node.classList.toggle(compactClass, compact);
    if (compact) {
      moveSections();
      app.shell.activateById('scpy-assistant-panel');
    } else {
      node.classList.remove(relocatedClass);
      for (const [widget, {running, browser, hidden}] of moved) {
        if (!widget.isDisposed && browser.sections.includes(widget)) {
          browser.removeSectionWidget(widget);
          running.reinsertSection(widget);
          const accordion = running.accordionPanel;
          const index = accordion?.widgets.indexOf(widget);
          if (index >= 0) {
            if (hidden) accordion.collapse(index); else accordion.expand(index);
          }
        }
      }
      moved.clear();
    }
  };

  const watchRunningSidebar = source => {
    describeLayouts(source);
    // Defer removal until the native sidebar has finished publishing the section.
    source.sectionAdded.connect(() => queueMicrotask(() => {describeLayouts(source); moveSections();}));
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
