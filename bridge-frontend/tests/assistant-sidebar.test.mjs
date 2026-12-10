import assert from 'node:assert/strict';
import test from 'node:test';
import { installSidebarMode } from '../assistant-sidebar.js';

class Signal {
  listeners = [];
  connect(listener) { this.listeners.push(listener); }
  emit(value) { for (const listener of this.listeners) listener(this, value); }
}

test('compact mode keeps late sessions and native running-panel activation in Files', async () => {
  const runningId = '@jupyterlab/running-extension:running-sessions';
  const browserId = '@jupyterlab/filebrowser-extension:default-file-browser';
  const sections = [];
  const source = {
    sectionAdded: new Signal(),
    getSections: () => [...sections],
    removeSectionById: id => sections.splice(sections.findIndex(section => section.id === id), 1)[0].widget,
    reinsertSection: widget => sections.push({id: widget.id, widget}),
  };
  const registry = {
    getSources: () => new Map([[runningId, {sidebar: source}]]),
    getTargets: () => new Map([[browserId, {panel: browser}]]),
    sourcePanelRegistered: new Signal(),
    targetPanelRegistered: new Signal(),
  };
  const browser = {
    sections: [],
    addSection(widget) { this.sections.push(widget); },
    removeSectionWidget(widget) { this.sections = this.sections.filter(section => section !== widget); },
  };
  const classes = new Set();
  const running = {id: 'jp-running-sessions', isVisible: false};
  let active;
  const shell = {
    node: {classList: {
      contains: key => classes.has(key),
      remove: key => classes.delete(key),
      toggle: (key, show) => show ? classes.add(key) : classes.delete(key),
    }},
    layoutModified: new Signal(),
    widgets: () => [running],
    activateById(id) { active = id; running.isVisible = id === running.id; },
  };
  let toggle;
  const commands = {addCommand: (_, command) => {toggle = command.execute;}, notifyCommandChanged() {}};
  installSidebarMode({shell, commands}, registry, null, {addItem() {}});
  const kernels = {id: 'kernels'};
  sections.push({id: kernels.id, widget: kernels});
  toggle();
  assert.deepEqual(browser.sections, [kernels]);

  const terminals = {id: 'terminals'};
  sections.push({id: terminals.id, widget: terminals});
  source.sectionAdded.emit({id: terminals.id, widget: terminals});
  await Promise.resolve();
  assert.deepEqual(browser.sections, [kernels, terminals]);

  shell.activateById(running.id);
  shell.layoutModified.emit();
  assert.equal(active, 'filebrowser');
  toggle();
  assert.deepEqual(browser.sections, []);
  assert.deepEqual(sections.map(section => section.widget), [kernels, terminals]);
});
