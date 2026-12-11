import { IFrame, MainAreaWidget } from '@jupyterlab/apputils';
import { Widget, Menu } from '@lumino/widgets';
import helpLinks from '../src/scpy_installer/assets/help-links.json';
import {MimeModel} from '@jupyterlab/rendermime';
import usage from '../docs/usage.md';
import whatsnew from '../docs/whatsnew.md';
import extensionHelp from '../docs/extension.md';

export function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  if (tag === 'button') {node.type = 'button'; node.title = text || '';}
  return node;
}

const resources = [
  ['docs', 'SpectroChemPy documentation', 'https://www.spectrochempy.fr/', true],
  ['gallery', 'SpectroChemPy gallery', 'https://www.spectrochempy.fr/latest/gettingstarted/examples/index.html', true],
  ['github', 'SpectroChemPy on GitHub', 'https://github.com/spectrochempy/spectrochempy'],
  ['issues', 'Report a SpectroChemPy issue', 'https://github.com/spectrochempy/spectrochempy/issues'],
  ['nmr-docs', 'SpectroChemPy NMR documentation', 'https://nmr.spectrochempy.fr/', true],
  ['nmr-github', 'SpectroChemPy NMR on GitHub', 'https://github.com/spectrochempy/spectrochempy_nmr'],
  ['nmr-issues', 'Report a SpectroChemPy NMR issue', 'https://github.com/spectrochempy/spectrochempy_nmr/issues'],
];

export function addAssistantResources(app, menu, homeCommand, hasNmr, rendermime) {
  const helpCommand = 'scpy-assistant:help';
  const whatsNewCommand = 'scpy-assistant:whats-new';
  const extensionHelpCommand = 'scpy-assistant:extension-help';
  for (const [command, label, title, markdown] of [[helpCommand,'SpectroChemPy Assistant user guide','Assistant user guide',usage],[whatsNewCommand,"What's new in Assistant","What's new",whatsnew],[extensionHelpCommand,'Independent extension installation','Independent installation',extensionHelp]]) {
  app.commands.addCommand(command, {
    label,
    execute: async () => {
      let tab = [...app.shell.widgets('main')].find(widget => widget.id === command);
      if (!tab) {
        const content = new Widget({node:element('section','scpy-assistant-user-guide')});
        const renderer = rendermime.createRenderer('text/markdown');
        content.node.appendChild(renderer.node);
        content.disposed.connect(() => renderer.dispose());
        tab = new MainAreaWidget({content}); tab.id = command;
        tab.title.label = title;
        app.shell.add(tab,'main');
        await renderer.renderModel(new MimeModel({data:{'text/markdown':markdown},trusted:false}));
      }
      app.shell.activateById(tab.id);
    },
  });
  }
  // Use one reusable Lab tab per reference; external browsing stays explicit.
  function openDocumentation(command, label, url, embed = true) {
    let tab = [...app.shell.widgets('main')].find(widget => widget.id === command);
    if (!tab) {
      const content = new Widget();
      content.addClass('scpy-resource-page');
      const link = element('a', '', 'Open in browser');
      link.href = url; link.target = '_blank'; link.rel = 'noopener noreferrer';
      content.node.appendChild(link);
      if (embed) {
        const frame = new IFrame({sandbox: ['allow-scripts', 'allow-downloads'], referrerPolicy: 'no-referrer'});
        frame.url = url;
        frame.node.querySelector('iframe').title = label;
        content.node.appendChild(frame.node);
        content.disposed.connect(() => frame.dispose());
      } else {
        content.node.appendChild(element('p', '',
          'This website prevents display inside JupyterLab. In Assistant Desktop, use the application window’s Help → Complementary libraries → ' + label + ' menu to read it inside the application, or choose Open in browser above.'));
      }
      tab = new MainAreaWidget({content});
      tab.id = command;
      tab.title.label = label;
      app.shell.add(tab, 'main');
    }
    app.shell.activateById(tab.id);
  }
  const entries = resources.map(([id, label, url, embed]) => {
    const command = 'scpy-assistant:resource-' + id;
    app.commands.addCommand(command, {
      label,
      isVisible: () => !id.startsWith('nmr-') || hasNmr(),
      execute: () => {
        if (!embed) {
          window.open(url, '_blank', 'noopener,noreferrer');
          return;
        }
        openDocumentation(command, label, url);
      },
    });
    return {command};
  });
  menu?.helpMenu.addGroup([{command: helpCommand}, {command: whatsNewCommand}, {command: extensionHelpCommand}, {command: homeCommand}, ...entries], 80);
  const groups = helpLinks.map(group => {
    const submenu = new Menu({commands:app.commands}); submenu.title.label = group.label;
    for (const link of group.links) {
      const command = 'scpy-assistant:resource-' + link.id;
      app.commands.addCommand(command, {label:link.label, execute:() => openDocumentation(command, link.label, link.url, link.embed !== false)});
      submenu.addItem({command});
    }
    return {type:'submenu',submenu};
  });
  menu?.helpMenu.addGroup(groups,90);
}

export function createAssistantHome({create, demo, gallery, openStudy}) {
  const content = new Widget({node: element('section', 'scpy-assistant-home')});
  const actions = element('div', 'scpy-home-actions');
  const buttons = [];
  for (const [heading, description, label, action] of [
    ['New study', 'Create a notebook and separate study notes.', 'New study…', create],
    ['FTIR example study', 'Explore a notebook with synthetic sample data.', 'Create FTIR example…', demo],
    ['Gallery examples', 'Explore notebooks from SpectroChemPy documentation.', 'Browse the gallery', gallery],
  ]) {
    const card = element('section', 'scpy-home-card');
    const button = element('button', '', label);
    button.onclick = action;
    buttons.push(button);
    card.append(element('h2', '', heading), element('p', '', description), button);
    actions.appendChild(card);
  }
  const status = element('p', 'scpy-assistant-muted');
  status.setAttribute('role', 'status');
  const studies = element('section', 'scpy-home-studies');
  const list = element('ul');
  studies.append(element('h2', '', 'Your studies'), list);
  content.node.append(element('h1', '', 'SpectroChemPy Assistant'), actions, status, studies);

  const widget = new MainAreaWidget({content});
  widget.id = 'scpy-assistant-home';
  widget.title.label = 'Assistant Home';
  return {
    widget,
    update(inventory, message, enabled, busy) {
      buttons[0].disabled = buttons[1].disabled = busy || !enabled;
      status.textContent = message;
      studies.hidden = !inventory.length;
      list.replaceChildren(...inventory.map(study => {
        const row = element('li');
        const button = element('button', '', study.title);
        button.disabled = busy;
        button.onclick = () => openStudy(study);
        row.appendChild(button);
        return row;
      }));
    },
  };
}
