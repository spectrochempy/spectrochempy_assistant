import { ILayoutRestorer } from '@jupyterlab/application';
import { Dialog, ICommandPalette, MainAreaWidget, showDialog } from '@jupyterlab/apputils';
import { IFileBrowserFactory } from '@jupyterlab/filebrowser';
import { appendSelectedData } from './selected-data';
import { IDocumentManager } from '@jupyterlab/docmanager';
import { IRenderMimeRegistry, MimeModel } from '@jupyterlab/rendermime';
import { ServerConnection } from '@jupyterlab/services';
import { LabIcon } from '@jupyterlab/ui-components';
import { Widget } from '@lumino/widgets';
import logo from '../src/scpy_installer/assets/scpy.png';
import './assistant-panel.css';
import { StudyNavigation } from './study-navigation';
import { otherStudyDocuments, prepareStudyClose, studySaveRestriction } from './study-tabs';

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
  constructor(platform, browseDirectories, defaultDataDir) {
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
    this.data.value = defaultDataDir || '';
    this.data.placeholder = platform === 'nt' ? 'D:\\Measurements (optional)' : '/path/to/measurements (optional)';
    field('Existing data folder on the Jupyter server (optional)', this.data);
    const browse = element('button', '', 'Browse...'); browse.type = 'button';
    this.node.appendChild(browse);
    if (defaultDataDir) this.node.appendChild(element('p', 'scpy-assistant-muted', 'Prefilled from SpectroChemPy preferences.datadir. Choose another folder below if needed.'));
    const browser = element('div', 'scpy-directory-browser'); browser.hidden = true;
    this.node.appendChild(browser);
    browser.appendChild(element('p', 'scpy-assistant-muted', 'Browse folders on the machine running JupyterLab. Nothing is uploaded or copied.'));
    const location = document.createElement('input'); location.setAttribute('aria-label', 'Folder path on Jupyter server');
    const navigation = element('div', 'scpy-directory-actions');
    const go = element('button', '', 'Go'); const up = element('button', '', 'Up'); const home = element('button', '', 'Home');
    for (const button of [go, up, home]) button.type = 'button';
    navigation.append(location, go, up, home); browser.appendChild(navigation);
    const message = element('p', 'scpy-assistant-muted'); message.setAttribute('role', 'status');
    const folders = document.createElement('select'); folders.size = 5; folders.setAttribute('aria-label', 'Subfolders');
    const use = element('button', '', 'Use this folder'); use.type = 'button';
    const descend = element('button', '', 'Open selected folder'); descend.type = 'button'; descend.disabled = true;
    const cancelBrowse = element('button', '', 'Cancel browsing'); cancelBrowse.type = 'button';
    const actions = element('div', 'scpy-directory-actions'); actions.append(descend, use, cancelBrowse);
    browser.append(message, folders, actions);
    let current = null;
    let loading = false;
    const loadDirectory = async path => {
      if (loading || this.isDisposed) return;
      loading = true; current = null;
      for (const control of [go, up, home, use, folders, descend]) control.disabled = true;
      message.textContent = 'Loading folders...';
      try {
        const result = await browseDirectories(path);
        if (this.isDisposed) return;
        current = result; location.value = result.path;
        folders.replaceChildren();
        for (const folder of result.folders) {
          const option = element('option', '', folder.name); option.value = folder.path; folders.appendChild(option);
        }
        folders.selectedIndex = -1;
        message.textContent = result.truncated ? 'First 1000 folders shown. Enter a full path to reach another folder.' :
          result.folders.length ? 'Double-click a subfolder or choose Open selected folder. Use this folder to confirm.' : 'No subfolders. You can use this folder.';
      } catch (error) {if (!this.isDisposed) message.textContent = error.message;}
      finally {
        loading = false;
        if (!this.isDisposed) {
          go.disabled = home.disabled = false;
          use.disabled = folders.disabled = !current;
          up.disabled = !current || current.parent === current.path;
        }
      }
    };
    const browseSelected = () => {if (folders.value) void loadDirectory(folders.value);};
    const finishBrowsing = () => {
      browser.hidden = true;
      this.data.setCustomValidity('');
      this.data.dispatchEvent(new Event('input', {bubbles:true}));
    };
    browse.addEventListener('click', () => {
      browser.hidden = false;
      this.data.setCustomValidity('Choose Use this folder or Cancel browsing first.');
      this.data.dispatchEvent(new Event('input', {bubbles:true}));
      void loadDirectory(this.data.value.trim());
    });
    go.addEventListener('click', () => {void loadDirectory(location.value.trim());});
    home.addEventListener('click', () => {void loadDirectory('');});
    up.addEventListener('click', () => {if (current) void loadDirectory(current.parent);});
    folders.addEventListener('dblclick', browseSelected);
    folders.addEventListener('change', () => {descend.disabled = !folders.value || loading;});
    descend.addEventListener('click', browseSelected);
    use.addEventListener('click', () => {
      if (!current) return;
      this.data.value = current.path;
      finishBrowsing(); this.data.focus();
    });
    cancelBrowse.addEventListener('click', () => {finishBrowsing(); browse.focus();});
    this.node.appendChild(element('p', 'scpy-assistant-muted', 'Leave empty to create a local data folder. Existing measurements are linked, never copied.'));
    this.link = document.createElement('input');
    this.link.type = 'checkbox'; this.link.checked = true; this.link.disabled = !this.data.value.trim();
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
  requires: [IDocumentManager, ICommandPalette, IRenderMimeRegistry, ILayoutRestorer, IFileBrowserFactory],
  activate: (app, manager, palette, rendermime, restorer, browsers) => {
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
    const useData = element('button', '', 'Use selected data...');
    const chat = element('button', '', 'Open study chat');
    const copyContext = element('button', '', 'Copy study context');
    for (const button of [open, notes, data, useData, chat, copyContext]) { button.type = 'button'; card.appendChild(button); }
    const chatHelp = element('p', 'scpy-assistant-muted'); card.appendChild(chatHelp);
    const studyBody = element('div', 'scpy-assistant-study-body');
    studyBody.append(card, element('p', 'scpy-assistant-footnote', 'Keep the method and results in your notebook. Use the study notes for context, decisions and construction history.'));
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
    let activeDocumentPath = '';
    let restoring = true;
    let visibleRightPanel = null;
    let navigation;
    let closingTabs = 0;
    let mainWasInert = false;
    let lastStudyMain = null;
    let platform = 'posix';
    let defaultDataDir = '';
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
      const chatAvailable = app.commands.hasCommand('jupyterlab-chat:open');
      chat.disabled = !item || !chatAvailable || busy;
      copyContext.disabled = useData.disabled = !item || busy;
      chatHelp.textContent = chatAvailable ? 'One saved conversation per study, beside the notebook. Opening it does not send a message. Copy the study context when needed.' :
        'Install the optional AI interface to enable study chats. You can still copy context for another AI client.';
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
      const currentContext = app.shell.currentWidget && manager.contextForWidget(app.shell.currentWidget);
      const visibleContext = [...app.shell.widgets('main')].filter(widget => widget.isVisible)
        .map(widget => manager.contextForWidget(widget)).find(context => context);
      const activePath = currentContext?.path || activeDocumentPath || visibleContext?.path;
      const activeStudy = activePath && result.studies.find(item => activePath.startsWith(item.folder + '/'));
      const previous = preferred || activeStudy?.folder || select.value;
      inventory = result.studies; platform = result.platform;
      defaultDataDir = result.default_data_dir || '';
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
    refresh.addEventListener('click', () => run(async () => {
      await load();
      if (selected()) await navigation.go(selected());
    }));
    select.addEventListener('change', () => run(async () => {
      const item = selected();
      if (item) await navigation.go(item, {notebook:true});
    }));
    open.addEventListener('click', () => run(async () => {
      const item = selected(); if (item) await navigation.go(item, {notebook:true});
    }));
    notes.addEventListener('click', () => run(async () => {
      const item = selected(); if (item) await app.commands.execute('docmanager:open', {path: item.notes, factory: 'Editor'});
      status.textContent = summary;
    }));
    data.addEventListener('click', () => run(async () => {
      const item = selected(); if (item?.data) await app.commands.execute('filebrowser:go-to-path', {path: item.data});
      status.textContent = summary;
    }));
    useData.addEventListener('click', () => run(async () => {
      const study = selected(); if (!study) return;
      const revision = navigation.revision;
      const current = () => selected()?.folder === study.folder && navigation.revision === revision;
      const browser = browsers.tracker.currentWidget || browsers.defaultBrowser;
      const selection = [...browser.selectedItems()];
      const form = new Widget({node:element('div', 'scpy-study-form')});
      const pathLabel = element('label', 'scpy-study-field', 'File or folder on the Jupyter server');
      const pathInput = document.createElement('input'); pathInput.setAttribute('aria-label', 'Selected data path');
      pathInput.value = selection.length === 1 ? selection[0].path : '';
      pathLabel.appendChild(pathInput);
      form.node.append(element('p', '', `Target: ${study.title} — ${study.notebook}`), pathLabel,
        element('p', 'scpy-assistant-muted', 'Select one item in the file browser first, or enter an absolute server path for external data. Nothing is copied.'));
      const result = await showDialog({title:'Use data in study notebook', body:form,
        buttons:[Dialog.cancelButton(), Dialog.okButton({label:'Preview cells'})]});
      if (!result.button.accept || !current()) return;
      const path = pathInput.value.trim();
      const fromBrowser = selection.length === 1 && path === selection[0].path;
      const plan = await request('POST', {study:study.folder, path, source:fromBrowser ? 'browser' : 'server'},
        settings.baseUrl.replace(/\/$/, '') + '/scpy-assistant/selected-data');
      if (!current()) throw new Error('The selected study changed. Choose the data again.');
      const body = new Widget({node:element('div', 'scpy-study-form')});
      body.node.append(element('p', '', `Add two cells to ${study.title} (${plan.notebook}).`),
        element('p', '', `${plan.kind}: ${plan.path}`));
      const readerLabel = element('label', 'scpy-study-field', 'Reading option');
      const reader = document.createElement('select'); reader.setAttribute('aria-label','Reading option');
      for (const option of plan.options) {const node=element('option','',option.label);node.value=option.id;reader.appendChild(node);}
      readerLabel.appendChild(reader);
      const code=element('pre','scpy-data-preview');
      const option = () => plan.options.find(value => value.id === reader.value);
      const preview = () => {code.textContent=option().code;}; reader.addEventListener('change',preview);preview();
      body.node.append(readerLabel,code,element('p','scpy-assistant-muted',
        'Append only: existing cells, results and unsaved edits are kept. No cells are run or saved by this action. The kernel should run from the study folder.'));
      const confirmed=await showDialog({title:'Add selected data to notebook?',body,
        buttons:[Dialog.cancelButton(),Dialog.okButton({label:'Add cells'})]});
      if (!confirmed.button.accept || !current()) return;
      const widget=manager.openOrReveal(plan.notebook,undefined,undefined,{activate:false});
      if (!widget) throw new Error('The study notebook could not be opened.');
      await widget.revealed;
      await widget.context.ready;
      appendSelectedData(widget,plan,option(),current);
      app.shell.activateById(widget.id);
      status.textContent='Data cells added. Review and run them when ready; save the notebook to keep your changes.';
    }));
    const chatEndpoint = settings.baseUrl.replace(/\/$/, '') + '/scpy-assistant/study-chat';
    const visibleRight = () => [...app.shell.widgets('right')].find(widget => widget.isVisible);
    const visibleChat = () => {const widget = visibleRight(); return widget?.hasClass('scpy-study-chat') ? widget : undefined;};
    const studyFor = widget => {
      const context = widget && manager.contextForWidget(widget);
      return context && inventory.find(item => context.path.startsWith(item.folder + '/'));
    };
    const pauseClosing = () => {
      const dock = app.shell.node.querySelector('#jp-main-dock-panel');
      if (!closingTabs) mainWasInert = dock?.inert || false;
      closingTabs++;
      if (dock) dock.inert = true;
      let released = false;
      const release = () => {
        if (released) return;
        released = true;
        closingTabs--;
        if (!closingTabs && dock) dock.inert = mainWasInert;
      };
      release.resumeInput = () => {if (dock) dock.inert = mainWasInert;};
      return release;
    };
    const chooseStudyClose = async (item, dirty) => {
      const body = new Widget({node:element('div')});
      body.node.style.cssText = 'max-width:620px;line-height:1.5';
      body.node.appendChild(element('p', '', `Switch to ${item.title} and close the other studies' tabs? These files have unsaved changes:`));
      const list = element('ul'); list.style.cssText = 'max-height:240px;overflow:auto;overflow-wrap:anywhere';
      for (const document of dirty) list.appendChild(element('li', '', document.path));
      body.node.appendChild(list);
      const restriction = studySaveRestriction(dirty);
      if (restriction) body.node.appendChild(element('p', '', restriction));
      body.node.appendChild(element('p', '', 'Study conversations and their unsent drafts remain available when you reopen the study.'));
      const buttons = [Dialog.cancelButton(), Dialog.createButton({label:'Keep tabs open', actions:['keep']})];
      if (!restriction) buttons.push(Dialog.okButton({label:'Save and switch', actions:['save']}));
      const result = await showDialog({title:'Save before changing study?', body, buttons});
      if (!result.button.accept) return 'cancel';
      return result.button.actions.includes('keep') ? 'keep' : 'save';
    };
    navigation = new StudyNavigation({
      select: (item, pending) => {
        if (!pending && studyFor(app.shell.currentWidget)?.folder === item.folder) lastStudyMain = app.shell.currentWidget;
        select.value = item.folder;
        if (pending || status.textContent === `Opening the conversation for ${item.title}...`) status.textContent = `Selected study: ${item.title}.`;
        for (const widget of app.shell.widgets('right')) {
          if (!widget.hasClass('scpy-study-chat')) continue;
          widget.node.inert = pending || studyFor(widget)?.folder !== item.folder;
          widget.node.setAttribute('aria-busy', String(pending));
        }
        render();
      },
      isChatVisible: () => !!visibleChat(),
      sidebarState: () => visibleRight()?.id || null,
      openNotebook: async (item, current, focus) => {
        const widget = manager.openOrReveal(item.notebook, undefined, undefined, {activate:false});
        if (!widget) throw new Error('The study notebook could not be opened.');
        await widget.revealed;
        if (!current()) return;
        activeDocumentPath = item.notebook;
        lastStudyMain = widget;
        app.shell.activateById(widget.id);
        if (focus === 'chat' && studyFor(visibleChat())?.folder === item.folder) app.shell.activateById(visibleChat().id);
      },
      openChat: async (item, current, {explicit, focus}) => {
        status.textContent = `Opening the conversation for ${item.title}...`;
        const result = await request('POST', {study:item.folder}, chatEndpoint);
        if (!current()) return;
        const widget = manager.openOrReveal(result.path, undefined, undefined, {activate:false});
        if (!widget) throw new Error('The study chat could not be opened.');
        widget.node.inert = true;
        widget.addClass('scpy-study-chat');
        if (![...app.shell.widgets('right')].includes(widget)) app.shell.add(widget, 'right', {rank:600});
        await widget.revealed;
        if (!current() || (!explicit && app.shell.rightCollapsed)) return;
        const main = app.shell.currentWidget;
        visibleRightPanel = widget.id;
        app.shell.activateById(widget.id);
        widget.fit();
        app.shell.fit();
        if (focus === 'notebook' && main) app.shell.activateById(main.id);
        status.textContent = result.created ? 'Study chat created. Check the selected agent before sending a message.' : 'Study chat reopened. Its history was kept.';
      },
      prepareSwitch: (item, current) => prepareStudyClose(item, {
        documents: () => otherStudyDocuments([...app.shell.widgets('main')], widget => manager.contextForWidget(widget), inventory, item),
        choose: chooseStudyClose, current, pause: pauseClosing,
        close: document => manager.closeFile(document.path),
        reopen: async document => {
          const widget = manager.openOrReveal(document.path, undefined, undefined, {activate:false});
          if (!widget) throw new Error(`Could not reopen ${document.path}`);
          await widget.revealed;
        }
      }),
      finishSwitch: (item, transition) => {
        if (!transition.closeTabs) return;
        for (const widget of [...app.shell.widgets('main'), ...app.shell.widgets('right')]) {
          const context = manager.contextForWidget(widget);
          const owner = studyFor(widget);
          if (owner && owner.folder !== item.folder && context?.path.endsWith('.chat')) widget.parent = null;
        }
        visibleRightPanel = visibleRight()?.id || null;
      },
      rollback: async (previous, current, restore) => {
        if (!current()) return;
        if (lastStudyMain && !lastStudyMain.isDisposed && studyFor(lastStudyMain)?.folder === previous.folder) app.shell.activateById(lastStudyMain.id);
        else await navigation.openNotebook(previous, current, 'notebook');
        if (restore && current()) restore();
        status.textContent = 'Study change cancelled. Your tabs are still open.';
      },
      failed: (error, sidebarUnchanged) => {
        if (sidebarUnchanged && visibleChat()) app.shell.collapseRight();
        status.textContent = error.message;
      }
    });
    chat.addEventListener('click', () => run(async () => {
      const item = selected();
      if (item) await navigation.go(item, {notebook:true, chat:true, focus:'chat'});
    }));
    copyContext.addEventListener('click', () => run(async () => {
      const item = selected(); if (!item) return;
      const result = await request('GET', undefined, chatEndpoint + '?study=' + encodeURIComponent(item.folder));
      try {
        if (!navigator.clipboard?.writeText) throw new Error('Clipboard unavailable');
        await navigator.clipboard.writeText(result.context);
        status.textContent = 'Study context copied. Paste it into the study chat; nothing was sent automatically.';
      } catch (_) {
        const body = new Widget({node:element('div')});
        const text = document.createElement('textarea'); text.value = result.context; text.readOnly = true;
        text.style.cssText = 'width:600px;max-width:70vw;height:260px;'; body.node.appendChild(text);
        await showDialog({title:'Copy study context', body, buttons:[Dialog.okButton({label:'Close'})], focusNodeSelector:'textarea'});
      }
    }));
    create.addEventListener('click', () => run(async () => {
      const directoryEndpoint = settings.baseUrl.replace(/\/$/, '') + '/scpy-assistant/directories';
      const result = await showDialog({title: 'New SpectroChemPy study', body: new StudyForm(platform,
        path => request('POST', {path}, directoryEndpoint), defaultDataDir),
        buttons: [Dialog.cancelButton(), Dialog.okButton({label: 'Create study'})], focusNodeSelector: 'input[name="title"]'});
      if (!result.button.accept) {status.textContent = summary; return;}
      status.textContent = 'Creating your study...';
      const item = await request('POST', result.value);
      await load(item.folder);
      await navigation.go(item, {notebook:true});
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
      if (restoring || closingTabs) return;
      const context = change.newValue && manager.contextForWidget(change.newValue);
      if (context) activeDocumentPath = context.path;
      const item = studyFor(change.newValue);
      if (item && item.folder !== navigation.study) void navigation.go(item);
      else if (item) lastStudyMain = change.newValue;
    });
    app.shell.layoutModified.connect(() => {
      if (restoring) return;
      const widget = visibleRight();
      const id = widget?.id || null;
      const oldRight = visibleRightPanel;
      if (id === visibleRightPanel) return;
      visibleRightPanel = id;
      const item = widget?.hasClass('scpy-study-chat') && studyFor(widget);
      if (item) void navigation.go(item, {notebook:true, chat:false, focus:'chat', restore:() => {
        visibleRightPanel = oldRight;
        if (oldRight) app.shell.activateById(oldRight); else app.shell.collapseRight();
      }});
      else navigation.cancelChat();
    });
    restorer.add(panel, 'scpy-assistant:panel');
    app.shell.add(panel, 'left', {rank: 600});
    const command = 'scpy-assistant:show';
    app.commands.addCommand(command, {label: 'SpectroChemPy Assistant', execute: () => {app.shell.activateById(panel.id); return run(async () => {await load(); if (selected()) await navigation.go(selected());});}});
    palette.addItem({command, category: 'SpectroChemPy'});
    app.restored.then(async () => {
      await run(() => load());
      const restoredStudy = selected();
      const restoredPath = app.shell.currentWidget && manager.contextForWidget(app.shell.currentWidget)?.path;
      // Restore existing study chat documents into the right sidebar without
      // disposing them. Each document keeps its own input model and draft.
      for (const widget of [...app.shell.widgets('main'), ...app.shell.widgets('right')]) {
        const context = manager.contextForWidget(widget);
        const item = context && inventory.find(item => context.path.startsWith(item.folder + '/') && context.path.endsWith('.chat'));
        if (item) {
          widget.addClass('scpy-study-chat'); widget.fit();
          if (![...app.shell.widgets('right')].includes(widget)) app.shell.add(widget, 'right', {rank:600});
        }
      }
      visibleRightPanel = visibleRight()?.id || null;
      restoring = false;
      if (restoredStudy) await navigation.go(restoredStudy, {notebook:!!restoredPath?.endsWith('.chat')});
      const generalChat = [...app.shell.widgets('left')].find(widget => widget.id === 'JupyterlabChat:sidepanel');
      if (generalChat?.isVisible) app.shell.activateById(panel.id);
    });
    render();
  }
};
