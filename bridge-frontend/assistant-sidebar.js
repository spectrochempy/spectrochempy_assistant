import { PageConfig } from '@jupyterlab/coreutils';

export function installSidebarMode(app, registry, menu, palette) {
  const runningId = '@jupyterlab/running-extension:running-sessions';
  const browserId = '@jupyterlab/filebrowser-extension:default-file-browser';
  const compactClass = 'scpy-compact-sidebar';
  const node = app.shell.node;
  const moved = new Map();

  const setCompact = compact => {
    const running = registry?.getSources().get(runningId)?.sidebar;
    const browser = registry?.getTargets().get(browserId)?.panel;
    if (compact && running && browser) {
      for (const section of running.getSections()) {
        const widget = running.removeSectionById(section.id);
        if (widget) {
          browser.addSection(widget);
          moved.set(widget, running);
        }
      }
    } else {
      for (const [widget, source] of moved) {
        if (!widget.isDisposed && browser.sections.includes(widget)) {
          browser.removeSectionWidget(widget);
          source.reinsertSection(widget);
        }
      }
      moved.clear();
    }
    node.classList.toggle(compactClass, compact);
    node.classList.toggle('scpy-sessions-in-files', compact && !!browser && !!running && !running.getSections().length);
    if (compact) app.shell.activateById('scpy-assistant-panel');
  };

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
    if (PageConfig.getOption('exposeAppInBrowser') === 'true') {
      setCompact(true);
      app.commands.notifyCommandChanged(command);
    }
  };
}
