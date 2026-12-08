import { Dialog, ICommandPalette, MainAreaWidget, showDialog } from '@jupyterlab/apputils';
import { IDocumentManager } from '@jupyterlab/docmanager';
import { IRenderMimeRegistry, MimeModel } from '@jupyterlab/rendermime';
import { ServerConnection } from '@jupyterlab/services';
import { LabIcon } from '@jupyterlab/ui-components';
import { Widget } from '@lumino/widgets';
import logo from '../src/scpy_installer/assets/scpy.png';
import './assistant-panel.css';

const assistantIcon = new LabIcon({
  name: 'scpy-assistant:studies',
  svgstr: '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path class="jp-icon3" fill="#616161" d="M3 3h18v2H5v14h16v2H3z"/><path class="jp-icon3" fill="none" stroke="#616161" stroke-width="2" stroke-linejoin="round" d="M6 15h3l2-8 3 10 2-5h5"/></svg>'
});

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

class StudyForm extends Widget {
  constructor(platform) {
    super({node: element('div', 'scpy-study-form')});
    const field = (label, input) => {
      const container = element('label', 'scpy-study-field', label);
      container.appendChild(input);
      this.node.appendChild(container);
    };
    this.studyTitle = document.createElement('input');
    this.studyTitle.name = 'title';
    this.studyTitle.required = true;
    this.studyTitle.maxLength = 160;
    this.studyTitle.placeholder = 'e.g. Polymer aging';
    field('Study title', this.studyTitle);
    this.language = document.createElement('select');
    this.language.name = 'language';
    for (const [value, text] of [['en', 'English'], ['fr', 'Français']]) {
      const option = element('option', '', text); option.value = value;
      this.language.appendChild(option);
    }
    field('Notebook and study notes language', this.language);
    this.data = document.createElement('input');
    this.data.name = 'data_dir';
    this.data.placeholder = platform === 'nt' ? 'D:\\Measurements (optional)' : '/path/to/measurements (optional)';
    field('Existing data folder on this computer (optional)', this.data);
    this.node.appendChild(element('p', 'scpy-assistant-muted', 'Leave empty to create a local data folder. Existing measurements are linked, never copied.'));
    this.link = document.createElement('input');
    this.link.type = 'checkbox'; this.link.checked = true; this.link.disabled = true;
    const linkLabel = element('label', 'scpy-study-check');
    linkLabel.append(this.link, document.createTextNode(' Show linked data in the file browser'));
    this.node.appendChild(linkLabel);
    this.data.addEventListener('input', () => {this.link.disabled = !this.data.value.trim();});
    this.node.appendChild(element('p', 'scpy-assistant-muted', 'Links do not make originals read-only. For unsupported links or Windows network folders, uncheck this option to use the external path only.'));
  }
  getValue() {
    return {title: this.studyTitle.value.trim(), language: this.language.value,
      data_dir: this.data.value.trim() || null, link_data: this.link.checked};
  }
}

export const assistantPlugin = {
  id: 'scpy-assistant:panel',
  autoStart: true,
  requires: [IDocumentManager, ICommandPalette, IRenderMimeRegistry],
  activate: (app, manager, palette, rendermime) => {
    const settings = app.serviceManager.serverSettings;
    const endpoint = settings.baseUrl.replace(/\/$/, '') + '/scpy-assistant/studies';
    const panel = new Widget({node: element('section', 'scpy-assistant-panel')});
    panel.id = 'scpy-assistant-panel';
    panel.node.setAttribute('aria-label', 'SpectroChemPy Assistant');
    panel.title.caption = 'SpectroChemPy Assistant';
    panel.title.icon = assistantIcon;
    panel.title.closable = false;
    const header = element('header', 'scpy-assistant-header');
    const image = document.createElement('img'); image.src = logo; image.alt = 'SpectroChemPy';
    header.append(image, element('h2', '', 'SpectroChemPy Assistant'));
    panel.node.append(header, element('p', 'scpy-assistant-intro', 'A home for your studies, notebooks and scientific context.'));
    const controls = element('div', 'scpy-assistant-controls');
    const create = element('button', 'scpy-assistant-primary', 'New study');
    const refresh = element('button', '', 'Refresh');
    controls.append(create, refresh); panel.node.appendChild(controls);
    const status = element('p', 'scpy-assistant-status', 'Loading your studies...');
    status.setAttribute('role', 'status'); status.setAttribute('aria-live', 'polite');
    panel.node.appendChild(status);
    const label = element('label', 'scpy-study-field', 'Your studies');
    const select = document.createElement('select'); select.setAttribute('aria-label', 'Your studies');
    label.appendChild(select); panel.node.appendChild(label);
    const card = element('div', 'scpy-assistant-card');
    const title = element('h3', '', 'Choose a study');
    const detail = element('p', 'scpy-assistant-muted', 'Create your first study or select one from the list.');
    card.append(title, detail);
    const open = element('button', 'scpy-assistant-primary', 'Open notebook');
    const notes = element('button', '', 'Open study notes');
    const data = element('button', '', 'Open data folder');
    for (const button of [open, notes, data]) { button.type = 'button'; card.appendChild(button); }
    const studyBody = element('div', 'scpy-assistant-study-body');
    studyBody.append(card, element('p', 'scpy-assistant-footnote', 'Keep the method and results in your notebook. Use STUDY.md for context, decisions and construction history.'));
    const tabs = element('div', 'scpy-assistant-tabs'); tabs.setAttribute('role', 'tablist');
    const studiesTab = element('button', '', 'Studies'); studiesTab.setAttribute('role', 'tab');
    const guidesTab = element('button', '', 'Guides'); guidesTab.setAttribute('role', 'tab');
    tabs.append(studiesTab, guidesTab);
    const guideBody = element('div', 'scpy-assistant-guide-body'); guideBody.hidden = true;
    panel.node.append(tabs, studyBody, guideBody);
    const domainLabel = element('label', 'scpy-study-field', 'Guide collection');
    const domains = document.createElement('select'); domains.setAttribute('aria-label', 'Guide collection');
    for (const [value, text] of [['all', 'All collections'], ['general', 'General spectroscopy'], ['nmr', 'NMR'], ['iris', 'IRIS']]) {
      const option = element('option', '', text); option.value = value; domains.appendChild(option);
    }
    domainLabel.appendChild(domains);
    const guideLabel = element('label', 'scpy-study-field', 'Scientific guide');
    const guides = document.createElement('select'); guides.setAttribute('aria-label', 'Scientific guide'); guideLabel.appendChild(guides);
    const guideCard = element('div', 'scpy-assistant-card');
    const guideTitle = element('h3', '', 'Choose a guide');
    const guideGoal = element('p', 'scpy-assistant-muted');
    const validation = element('p', 'scpy-guide-validation', 'Sources checked · Not executed');
    const prerequisite = element('p', 'scpy-assistant-muted');
    const viewGuide = element('button', '', 'Open guide');
    const copyRequest = element('button', '', 'Copy request');
    const adaptGuide = element('button', 'scpy-assistant-primary', 'Adapt in study');
    guideCard.append(guideTitle, guideGoal, validation, prerequisite, viewGuide, copyRequest, adaptGuide);
    guideBody.append(domainLabel, guideLabel, guideCard, element('p', 'scpy-assistant-footnote',
      'Open a reference, copy its request to your AI chat, or adapt an editable copy in the selected study. Save your edits before copying the request. No analysis is run by these buttons.'));
    const chooseTab = value => {
      studyBody.hidden = value !== 'studies'; guideBody.hidden = value !== 'guides';
      studiesTab.setAttribute('aria-selected', String(value === 'studies'));
      guidesTab.setAttribute('aria-selected', String(value === 'guides'));
    };
    studiesTab.addEventListener('click', () => chooseTab('studies'));
    guidesTab.addEventListener('click', () => chooseTab('guides'));
    chooseTab('studies');
    let guideInventory = [];
    const guideEndpoint = settings.baseUrl.replace(/\/$/, '') + '/scpy-assistant/guides';
    const currentGuide = () => guideInventory.find(item => item.id === guides.value);
    const renderGuide = () => {
      const guide = currentGuide();
      guideTitle.textContent = guide ? guide.title : 'Choose a guide';
      guideGoal.textContent = guide ? guide.goal : '';
      validation.textContent = guide ? `${guide.status === 'source_checked' ? 'Sources checked' : 'Source check: ' + guide.status} · ${guide.execution_status === 'not_run' ? 'Not executed in this delivery' : 'Execution status: ' + guide.execution_status}` : '';
      prerequisite.textContent = guide ? 'Workspace check: ' + guide.prerequisites.reason : '';
      prerequisite.dataset.state = guide?.prerequisites.state || '';
      viewGuide.disabled = copyRequest.disabled = !guide || busy;
      adaptGuide.disabled = !guide || !selected() || busy;
      domains.disabled = guides.disabled = busy;
    };
    const filterGuides = () => {
      const previous = guides.value;
      guides.replaceChildren();
      for (const item of guideInventory.filter(item => domains.value === 'all' || item.domain === domains.value)) {
        const option = element('option', '', item.title + (item.prerequisites.state === 'detected' ? '' : ' — check prerequisites'));
        option.value = item.id; guides.appendChild(option);
      }
      if ([...guides.options].some(option => option.value === previous)) guides.value = previous;
      renderGuide();
    };
    domains.addEventListener('change', filterGuides);
    guides.addEventListener('change', renderGuide);

    let inventory = [];
    let platform = 'posix';
    let busy = false;
    let summary = '';
    const selected = () => inventory.find(item => item.folder === select.value);
    const render = () => {
      const item = selected();
      title.textContent = item ? item.title : 'Choose a study';
      detail.textContent = item ? `${item.language === 'fr' ? 'French' : 'English'} documents · ${
        item.data_mode === 'external-path' ? 'External data path (not shown in the file browser)' :
          item.data_available ? (item.data_mode === 'local' ? 'Local data folder' : 'Linked original data') : 'Data folder unavailable: check the disk or link'}` : 'Create your first study or select one from the list.';
      open.disabled = notes.disabled = !item || busy;
      data.disabled = !item || !item.data || !item.data_available || busy;
      create.disabled = refresh.disabled = select.disabled = busy;
      renderGuide();
    };
    const request = async (method = 'GET', value, url = endpoint) => {
      const response = await ServerConnection.makeRequest(url, {
        method, ...(value === undefined ? {} : {body: JSON.stringify(value), headers: {'Content-Type': 'application/json'}})
      }, settings);
      const result = await response.json();
      if (!response.ok) throw new Error(result.message || `Request failed (${response.status})`);
      return result;
    };
    const load = async preferred => {
      const result = await request();
      const previous = preferred || select.value;
      inventory = result.studies; platform = result.platform;
      select.replaceChildren();
      if (!inventory.length) {
        const option = element('option', '', 'No studies yet'); option.value = ''; select.appendChild(option);
      }
      for (const item of inventory) {
        const option = element('option', '', item.title); option.value = item.folder; select.appendChild(option);
      }
      if (inventory.some(item => item.folder === previous)) select.value = previous;
      summary = `SpectroChemPy ${result.spectrochempy} · ${inventory.length} ${inventory.length === 1 ? 'study' : 'studies'}${result.skipped ? ` · ${result.skipped} unrecognized folder(s) skipped` : ''}`;
      status.textContent = summary;
      const catalogue = await request('GET', undefined, guideEndpoint);
      guideInventory = catalogue.guides;
      filterGuides();
      render();
    };
    const run = async action => {
      if (busy) return;
      busy = true; render();
      try { await action(); }
      catch (error) {status.textContent = error.message;}
      finally {busy = false; render();}
    };
    refresh.addEventListener('click', () => run(() => load()));
    select.addEventListener('change', render);
    open.addEventListener('click', () => run(async () => {
      const item = selected(); if (item) await app.commands.execute('docmanager:open', {path: item.notebook});
      status.textContent = summary;
    }));
    notes.addEventListener('click', () => run(async () => {
      const item = selected(); if (item) await app.commands.execute('docmanager:open', {path: item.notes, factory: 'Editor'});
      status.textContent = summary;
    }));
    data.addEventListener('click', () => run(async () => {
      const item = selected(); if (item?.data) await app.commands.execute('filebrowser:go-to-path', {path: item.data});
      status.textContent = summary;
    }));
    create.addEventListener('click', () => run(async () => {
      const result = await showDialog({title: 'New SpectroChemPy study', body: new StudyForm(platform),
        buttons: [Dialog.cancelButton(), Dialog.okButton({label: 'Create study'})], focusNodeSelector: 'input[name="title"]'});
      if (!result.button.accept) {status.textContent = summary; return;}
      status.textContent = 'Creating your study...';
      const item = await request('POST', result.value);
      await load(item.folder);
      await app.commands.execute('docmanager:open', {path: item.notebook});
    }));
    const guideDetails = async () => {
      const study = selected();
      return request('GET', undefined, guideEndpoint + '/' + currentGuide().id + (study ? '?study=' + encodeURIComponent(study.folder) : ''));
    };
    viewGuide.addEventListener('click', () => run(async () => {
      const guide = await guideDetails();
      const id = 'scpy-reference-guide-' + guide.id;
      const existing = [...app.shell.widgets('main')].find(widget => widget.id === id);
      if (existing) {app.shell.activateById(id); return;}
      const renderer = rendermime.createRenderer('text/markdown');
      renderer.addClass('scpy-reference-guide');
      await renderer.renderModel(new MimeModel({data: {'text/markdown': guide.markdown}, trusted: false}));
      const viewer = new MainAreaWidget({content: renderer});
      viewer.id = id; viewer.title.label = guide.title; viewer.title.caption = 'Reference guide (read-only)';
      app.shell.add(viewer, 'main'); app.shell.activateById(id);
      status.textContent = 'Reference guide opened. Sources checked; workflow execution remains to be verified.';
    }));
    copyRequest.addEventListener('click', () => run(async () => {
      const guide = await guideDetails();
      if (guide.study_copy) {
        const common = guide.study_copy.replace(/guide\.md$/, 'COMMON.md');
        const dirty = [...app.shell.widgets('main')].some(widget => {
          const context = manager.contextForWidget(widget);
          return context && [guide.study_copy, common].includes(context.path) && context.model.dirty;
        });
        if (dirty) {status.textContent = 'Save your adapted guide or shared notes before copying the request. No save was requested.'; return;}
      }
      try {
        if (!navigator.clipboard?.writeText) throw new Error('Clipboard unavailable');
        await navigator.clipboard.writeText(guide.prompt);
        status.textContent = guide.study_copy ? 'Request copied. It points to your adapted study guide.' : 'Request copied with the guide context. Paste it into your AI chat.';
      } catch (_) {
        const body = new Widget({node: element('div')});
        body.node.appendChild(element('p', '', 'Select the request and copy it manually.'));
        const text = document.createElement('textarea'); text.value = guide.prompt; text.readOnly = true;
        text.style.cssText = 'width:600px;max-width:70vw;height:300px;'; body.node.appendChild(text);
        await showDialog({title: 'Copy guide request', body, buttons: [Dialog.okButton({label: 'Close'})], focusNodeSelector: 'textarea'});
      }
    }));
    adaptGuide.addEventListener('click', () => run(async () => {
      const study = selected();
      if (!study) return;
      const copy = await request('POST', {study: study.folder}, guideEndpoint + '/' + currentGuide().id);
      await app.commands.execute('docmanager:open', {path: copy.path, factory: 'Editor'});
      status.textContent = copy.created ? 'Editable guide added to the study. Its provenance is saved alongside it.' : 'Existing study guide opened. Your edits were kept.';
    }));
    app.shell.currentChanged.connect((sender, change) => {
      const context = change.newValue && manager.contextForWidget(change.newValue);
      const item = context && inventory.find(item => context.path.startsWith(item.folder + '/'));
      if (item) {select.value = item.folder; render();}
    });
    app.shell.add(panel, 'left', {rank: 600});
    const command = 'scpy-assistant:show';
    app.commands.addCommand(command, {label: 'SpectroChemPy Assistant', execute: () => {app.shell.activateById(panel.id); return run(() => load());}});
    palette.addItem({command, category: 'SpectroChemPy'});
    app.restored.then(() => run(() => load()));
    render();
  }
};
