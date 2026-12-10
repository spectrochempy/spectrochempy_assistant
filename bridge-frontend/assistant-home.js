import { IFrame, MainAreaWidget } from '@jupyterlab/apputils';
import { Widget } from '@lumino/widgets';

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

export function addAssistantResources(app, menu, homeCommand, hasNmr) {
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
        let tab = [...app.shell.widgets('main')].find(widget => widget.id === command);
        if (!tab) {
          const content = new Widget();
          content.addClass('scpy-resource-page');
          const frame = new IFrame({sandbox: ['allow-scripts', 'allow-downloads'], referrerPolicy: 'no-referrer'});
          frame.url = url;
          frame.node.querySelector('iframe').title = label;
          const link = element('a', '', 'Open in browser');
          link.href = url; link.target = '_blank'; link.rel = 'noopener noreferrer';
          content.node.append(link, frame.node);
          content.disposed.connect(() => frame.dispose());
          tab = new MainAreaWidget({content});
          tab.id = command;
          tab.title.label = label;
          app.shell.add(tab, 'main');
        }
        app.shell.activateById(tab.id);
      },
    });
    return {command};
  });
  menu?.helpMenu.addGroup([{command: homeCommand}, ...entries], 80);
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
