import { ILayoutRestorer } from '@jupyterlab/application';
import { Dialog, ICommandPalette, IMovableSectionRegistry, MainAreaWidget, showDialog } from '@jupyterlab/apputils';
import { IFileBrowserFactory } from '@jupyterlab/filebrowser';
import { IMainMenu } from '@jupyterlab/mainmenu';
import { ActiveGuides, inspectDatasets, resolveDataset, StudyContextPersistence } from './active-context';
import { IDocumentManager } from '@jupyterlab/docmanager';
import { IRenderMimeRegistry, MimeModel } from '@jupyterlab/rendermime';
import { ServerConnection } from '@jupyterlab/services';
import { LabIcon } from '@jupyterlab/ui-components';
import { Widget } from '@lumino/widgets';
import logo from '../src/scpy_installer/assets/scpy.png';
import './assistant-panel.css';
import { addAssistantResources, element } from './assistant-home';
import { installSidebarMode } from './assistant-sidebar';
import { StudyNavigation, studyFromStartup } from './study-navigation';
import { otherStudyDocuments, prepareStudyClose, studySaveRestriction } from './study-tabs';

const assistantIcon = new LabIcon({
  name: 'scpy-assistant:studies',
  svgstr: '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path class="jp-icon3" fill="#616161" d="M3 3h18v2H5v14h16v2H3z"/><path class="jp-icon3" fill="none" stroke="#616161" stroke-width="2" stroke-linejoin="round" d="M6 15h3l2-8 3 10 2-5h5"/></svg>'
});

class StudyForm extends Widget {
  constructor(platform, browseDirectories, defaultDataDir, demo) {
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
    this.demo = demo;
    if (demo) {
      this.studyTitle.value = 'Example FTIR study';
      this.node.appendChild(element('p', 'scpy-assistant-muted', 'The study includes a synthetic FTIR dataset.'));
      return;
    }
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
    if (this.demo) return {title: this.studyTitle.value.trim(), language: this.language.value, demo: true};
    return {title: this.studyTitle.value.trim(), language: this.language.value,
      data_dir: this.data.value.trim() || null, link_data: this.link.checked};
  }
}

export const assistantPlugin = {
  id: 'scpy-assistant:panel',
  autoStart: true,
  requires: [IDocumentManager, ICommandPalette, IRenderMimeRegistry, ILayoutRestorer, IFileBrowserFactory],
  optional: [IMainMenu, IMovableSectionRegistry],
  activate: (app, manager, palette, rendermime, restorer, browsers, menu, sections) => {
    const settings = app.serviceManager.serverSettings;
    const endpoint = settings.baseUrl.replace(/\/$/, '') + '/scpy-assistant/studies';
    const panel = new Widget({node: element('section', 'scpy-assistant-panel')});
    panel.id = 'scpy-assistant-panel';
    panel.node.setAttribute('aria-label', 'SpectroChemPy Assistant');
    panel.title.caption = 'SpectroChemPy Assistant';
    panel.title.icon = assistantIcon;
    panel.title.closable = false;
    const header = element('header', 'scpy-assistant-header');
    const image = document.createElement('img');
    image.src = logo; image.alt = 'SpectroChemPy';
    const homeButton = element('button', 'scpy-assistant-home-button', '← Home');
    const homeCommand = 'scpy-assistant:home';
    const desktop = /SpectroChemPyAssistantDesktop\/1/.test(navigator.userAgent);
    homeButton.hidden = !desktop;
    homeButton.title = 'Return to Assistant Home. Open notebooks and chats stay available.';
    homeButton.onclick = () => app.commands.execute(homeCommand);
    header.append(image, element('h2', '', 'Study'), homeButton);
    panel.node.append(header);
    const controls = element('div', 'scpy-assistant-controls');
    const create = element('button', 'scpy-assistant-primary', 'New study');
    const refresh = element('button', '', 'Refresh');
    controls.append(create, refresh);
    const status = element('p', 'scpy-assistant-status', 'Loading your studies...');
    status.setAttribute('role', 'status'); status.setAttribute('aria-live', 'polite');
    const busyNotice = element('p', 'scpy-operation-status', 'Working…');
    busyNotice.hidden = true; busyNotice.setAttribute('role','status');
    panel.node.append(status,busyNotice);
    const label = element('label', 'scpy-study-field', 'Current study');
    const select = document.createElement('select'); select.setAttribute('aria-label', 'Your studies');
    label.appendChild(select); panel.node.appendChild(label);
    const card = element('div', 'scpy-assistant-card');
    const title = element('h3', '', 'Choose a study');
    const detail = element('p', 'scpy-assistant-muted', 'Create your first study or select one from the list.');
    card.append(title, detail);
    const open = element('button', 'scpy-assistant-primary', 'Open notebook');
    const notes = element('button', '', 'Open study notes');
    const data = element('button', '', 'Browse data…');
    const chat = element('button', '', 'Open study chat');
    const copyContext = element('button', '', 'Copy study context');
    notes.classList.add('scpy-quiet');
    notes.textContent = 'Study notes';
    const dataTitle = element('h3', '', 'Data');
    const dataSummary = element('p', 'scpy-data-summary');
    const dataMetadata = element('p', 'scpy-data-metadata');
    const aiSettings = element('button', 'scpy-quiet', 'Configure AI…');
    aiSettings.title = 'Configure Jupyternaut or an optional external AI connector. No message is sent.';
    const hideChat = element('button', 'scpy-quiet', 'Hide chat');
    const aiFooter = element('footer', 'scpy-panel-footer');
    const aiState = element('p', 'scpy-panel-ai-state', 'No AI configured');
    const chatOptions = element('details', 'scpy-chat-options');
    const chatOptionsLabel = element('summary', '', 'Study chat');
    chatOptionsLabel.title = 'Open or hide the study conversation, or configure AI.';
    const chatMenu = element('div', 'scpy-chat-menu');
    chatOptions.append(chatOptionsLabel, chatMenu);
    const configureEmpty = element('button', 'scpy-quiet', 'Configure AI…');
    configureEmpty.onclick = () => aiSettings.click();
    hideChat.textContent = 'Hide side panel';
    hideChat.onclick = () => {app.shell.collapseRight(); chatOptions.open = false; hideChat.hidden = true;};
    chatMenu.append(chat, hideChat, aiSettings);
    aiFooter.append(aiState, configureEmpty, chatOptions);
    card.append(notes, dataTitle, dataSummary, dataMetadata, data);
    const setupChat = element('button', '', 'Set up study chat…');
    setupChat.title = 'Open the native chat to select Jupyternaut and a model. Opening it sends no message.';
    setupChat.onclick = () => chat.click();
    const more = element('details', 'scpy-study-more');
    const moreLabel = element('summary', '', 'More…');
    moreLabel.title = 'Additional study actions for use with other AI clients.';
    more.append(moreLabel, open, controls, setupChat, copyContext);
    for (const [button, hint] of [
      [create, 'Create a study with a minimal notebook and separate study notes.'],
      [refresh, 'Refresh the study list without changing notebooks or data.'],
      [open, 'Open or reveal this study’s notebook without running any cells.'],
      [notes, 'Open this study’s notes, decisions and construction history.'],
      [data, 'Browse the study’s data folder without loading data. Select a file or folder to include it in chat context.'],
      [chat, 'Open this study’s conversation. Opening chat sends no message.'],
      [copyContext, 'Copy study context for an external AI client. Managed study chats receive context automatically.']
    ]) button.title = hint;
    const chatHelp = element('p', 'scpy-assistant-muted'); card.appendChild(chatHelp);
    const studyBody = element('div', 'scpy-assistant-study-body');
    studyBody.append(card);
    const guideBody = element('details', 'scpy-assistant-guide-body');
    guideBody.appendChild(element('summary', '', 'Guides & examples'));
    const guideSection = element('section', 'scpy-panel-guides');
    guideSection.append(element('h3', 'scpy-section-label', 'Guides'), guideBody);
    const guideOverview = element('div', 'scpy-guide-overview');
    const guideChooser = element('section', 'scpy-guide-chooser');
    const changeGuide = element('button', 'scpy-quiet', 'Change guide…');
    const referenceGuide = element('button', 'scpy-quiet', 'Open reference ↗');
    guideBody.append(guideOverview, referenceGuide, changeGuide);
    panel.node.append(studyBody, guideSection);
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
    const activeGuides = new ActiveGuides((study,state)=>persistence.changed(study,state));
    const contextCard = element('details', 'scpy-active-context');
    contextCard.appendChild(element('summary', '', 'Active context & steps'));
    const contextSummary = element('div', 'scpy-assistant-muted scpy-context-summary');
    const contextDataset = element('span', '', 'Dataset: automatic on next message');
    const contextSaveStatus = element('p','scpy-context-save');
    contextSaveStatus.setAttribute('role','status');
    panel.node.appendChild(contextSaveStatus);
    const activeList = element('div', 'scpy-active-guides');
    const inspectButton = element('button', 'scpy-context-change', 'Change…');
    inspectButton.title = 'Override automatic selection with a dataset already loaded in this notebook’s kernel. No data are loaded or processed.';
    inspectButton.setAttribute('aria-label', 'Change loaded dataset');
    const datasetRow = element('div', 'scpy-context-dataset');
    datasetRow.append(contextDataset, inspectButton);
    contextCard.append(contextSummary, datasetRow, activeList);
    const activateGuide = element('button', 'scpy-assistant-primary', 'Use as context');
    const guideGoal = element('p', 'scpy-assistant-muted');
    const validation = element('p', 'scpy-guide-validation', 'Sources checked · Not executed');
    const prerequisite = element('p', 'scpy-assistant-muted');
    const viewGuide = element('button', '', 'Open guide');
    const copyRequest = element('button', '', 'Copy request');
    const adaptGuide = element('button', 'scpy-assistant-primary', 'Adapt in study');
    guideCard.append(guideTitle, guideGoal, validation, prerequisite, activateGuide, viewGuide, copyRequest, adaptGuide);
    guideChooser.append(domainLabel, guideLabel, guideCard, element('p', 'scpy-assistant-footnote',
      'Activate complementary guides as chat context. Edit or disable their steps below. No analysis runs on selection; Copy request remains available for external clients.'));
    for (const [button, hint] of [
      [activateGuide, 'Include this guide and its editable steps in subsequent study-chat requests.'],
      [viewGuide, 'Read the selected guide without sending it to the agent.'],
      [copyRequest, 'Copy a guide request for an external AI client. Managed study chats use active guides automatically.'],
      [adaptGuide, 'Create or open a study-specific guide copy without changing the catalogue.']
    ]) button.title = hint;
    guideChooser.append(contextCard, more);
    panel.node.appendChild(aiFooter);
    // Keep the existing catalogue and editor in one on-demand dialog. Detach
    // before disposal so their controls and study state remain available.
    let chooserOpen = false;
    changeGuide.onclick = async () => {
      if (chooserOpen) return;
      chooserOpen = true;
      const body = new Widget({node:element('div', 'scpy-guide-dialog')});
      body.node.appendChild(guideChooser);
      try {
        await showDialog({title:'Guides & study tools', body, buttons:[Dialog.okButton({label:'Done'})]});
      } finally {
        guideChooser.remove(); chooserOpen = false; render();
      }
    };
    referenceGuide.onclick = () => {
      const first = selected() && activeGuides.forStudy(selected().folder).guides[0];
      if (!first) return;
      domains.value = 'all'; filterGuides(); guides.value = first.id; renderGuide(); viewGuide.click();
    };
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
      activateGuide.disabled = !guide || !selected() || busy;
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
    let agents = [];
    let jupyternautConfigured = false;
    let rememberedAI = false;
    let rememberedName = '';
    let nmr = false;
    let workspacePath = '';
    let busy = false;
    let summary = '';
    const selected = () => inventory.find(item => item.folder === select.value);
    const render = () => {
      const item = selected();
      busyNotice.hidden = !busy;
      document.documentElement.dataset.scpyBusy = String(busy);
      title.hidden = detail.hidden = true;
      title.textContent = item ? item.title : 'Choose a study';
      detail.textContent = item ? `${item.language === 'fr' ? 'French' : 'English'} documents · ${
        item.data_mode === 'external-path' ? 'External data path (not shown in the file browser)' :
          item.data_available ? (item.data_mode === 'local' ? 'Local data folder' : 'Linked original data') : 'Data folder unavailable: check the disk or link'}` : 'Create your first study or select one from the list.';
      open.disabled = notes.disabled = !item || busy;
      data.disabled = !item || !item.data || !item.data_available || busy;
      const chatAvailable = app.commands.hasCommand('jupyterlab-chat:open');
      const currentChatVisible = !!item && [...app.shell.widgets('right')].some(widget => widget.isVisible && widget.hasClass('scpy-study-chat') && manager.contextForWidget(widget)?.path?.startsWith(item.folder + '/'));
      chat.hidden = !chatAvailable || !(agents.length || jupyternautConfigured || rememberedAI || currentChatVisible);
      chat.textContent = 'Open study chat';
      chatOptions.hidden = chat.hidden;
      configureEmpty.hidden = !chat.hidden;
      configureEmpty.disabled = busy;
      aiState.textContent = chat.hidden ? 'No AI configured' : rememberedName || (jupyternautConfigured ? 'Jupyternaut' : agents.length ? agents.map(name => ({codex:'Codex',claude:'Claude',mistral:'Mistral',opencode:'OpenCode'}[name] || name)).join(', ') : 'Study conversation');
      aiState.title = 'Installation or a remembered choice does not verify account access. No model request is sent on opening.';
      setupChat.hidden = !chat.hidden || !chatAvailable;
      setupChat.disabled = !item || busy;
      hideChat.hidden = chat.hidden || ![...app.shell.widgets('right')].some(widget => widget.isVisible && widget.hasClass('scpy-study-chat'));
      aiSettings.disabled = busy;
      chat.disabled = !item || !chatAvailable || busy;
      copyContext.disabled = !item || busy;
      renderActiveContext();
      chatHelp.hidden = true;
      chat.title = 'Open this study’s saved chat. Check the selected agent and model before sending. Account access has not been tested.';
      create.disabled = refresh.disabled = select.disabled = busy;
      renderGuide();
    };
    const request = async (method = 'GET', value, url = endpoint, options = {}) => {
      const response = await ServerConnection.makeRequest(url, {
        ...options, method, ...(value === undefined ? {} : {body: JSON.stringify(value), headers: {'Content-Type': 'application/json'}})
      }, settings);
      const result = await response.json();
      if (!response.ok) throw new Error(result.message || `Request failed (${response.status})`);
      return result;
    };
    async function updateAI() {
      try {
        const value = await request('GET', undefined, settings.baseUrl.replace(/\/$/, '') + '/scpy-assistant/ai-preference');
        rememberedAI = !!value.persona_id; rememberedName = rememberedAI ? value.name || '' : '';
      } catch {rememberedAI = false; rememberedName = '';}
      jupyternautConfigured = false;
      if (app.commands.hasCommand('@jupyter-ai/jupyternaut:open-settings')) {
        try {
          const config = await request('GET', undefined, settings.baseUrl.replace(/\/$/, '') + '/api/jupyternaut/config');
          jupyternautConfigured = !!config.model_provider_id || !!config.custom_models?.length;
        } catch { /* Configuration remains accessible after a failed status read. */ }
      }
    }
    aiSettings.onclick = () => run(async () => {
      if (desktop) {window.location.assign(settings.baseUrl.replace(/\/$/, '') + '/scpy-assistant/desktop/ai-settings'); return;}
      if (app.commands.hasCommand('@jupyter-ai/jupyternaut:open-settings')) {
        await app.commands.execute('@jupyter-ai/jupyternaut:open-settings');
      } else {
        await showDialog({title:'AI settings', body:'Install the optional AI interface or external connectors from Assistant Home → Settings → AI connectors. Your notebook remains usable without AI.', buttons:[Dialog.okButton()]});
      }
    });
    window.addEventListener('focus', () => {void updateAI().then(render);});
    const contextEndpoint = settings.baseUrl.replace(/\/$/, '') + '/scpy-assistant/active-context';
    const persistence = new StudyContextPersistence(
      study=>request('GET',undefined,contextEndpoint+'?study='+encodeURIComponent(study)),
      (study,value)=>request('PUT',{study,...value},contextEndpoint,{keepalive:true}),
      (study,entry)=>{if(selected()?.folder===study){contextSaveStatus.textContent=entry.message;contextSaveStatus.dataset.state=entry.error?'missing':'';}}
    );
    window.addEventListener('pagehide',()=>{persistence.flushAll();});
    const load = async preferred => {
      const result = await request();
      const currentContext = app.shell.currentWidget && manager.contextForWidget(app.shell.currentWidget);
      const visibleContext = [...app.shell.widgets('main')].filter(widget => widget.isVisible)
        .map(widget => manager.contextForWidget(widget)).find(context => context);
      const activePath = currentContext?.path || activeDocumentPath || visibleContext?.path;
      const activeStudy = activePath && result.studies.find(item => activePath.startsWith(item.folder + '/'));
      const previous = preferred || activeStudy?.folder || select.value;
      inventory = result.studies; platform = result.platform;
      agents = result.agents || [];
      await updateAI();
      await Promise.all(inventory.map(item=>persistence.load(item.folder,activeGuides.forStudy(item.folder))));
      defaultDataDir = result.default_data_dir || '';
      workspacePath = result.workspace_path || '';
      if (nmr !== !!result.nmr) {
        nmr = !!result.nmr;
        for (const id of ['nmr-docs', 'nmr-github', 'nmr-issues']) {
          app.commands.notifyCommandChanged('scpy-assistant:resource-' + id);
        }
      }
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
      // Startup documents may finish opening while catalogue/context requests run.
      // Re-read the visible document after those awaits rather than keeping a stale first study.
      const latestContext = app.shell.currentWidget && manager.contextForWidget(app.shell.currentWidget);
      const visiblePaths = [...app.shell.widgets('main')].filter(widget => widget.isVisible).map(widget => manager.contextForWidget(widget)?.path);
      const latestStudy = !preferred && studyFromStartup(inventory, [latestContext?.path, activeDocumentPath, ...visiblePaths], window.location.pathname);
      if (latestStudy) select.value = latestStudy.folder;
      filterGuides();
      render();
    };
    const selectedFile = (capture = false) => {
      const browser = browsers.tracker.currentWidget || browsers.defaultBrowser;
      const items = browser ? [...browser.selectedItems()] : [];
      const study=selected();if(!study)return null;
      const state=activeGuides.forStudy(study.folder);
      if(!capture)return state.selectedDataset || null;
      if(items.length>1){
        if(capture && state.selectedDataset){state.selectedDataset=null;activeGuides.changed(study.folder);}
        return null;
      }
      if(items.length===1){
        const path=items[0].path;
        if(path!==study.folder && !/\.(ipynb|chat|md|json|py)$/i.test(path) && state.selectedDataset?.path!==path){
          state.selectedDataset={path};activeGuides.changed(study.folder);
        }
      }
      return state.selectedDataset||null;
    };
    function renderActiveContext() {
      const study = selected();
      contextCard.hidden = !study;
      if (!study) return;
      const state = activeGuides.forStudy(study.folder);
      const saved=persistence.entries.get(study.folder);
      contextSaveStatus.textContent=saved?.message || "Loading saved context…";
      contextSaveStatus.dataset.state=saved?.error?"missing":"";
      const source = selectedFile();
      const sourceText = source?.path || study.data || 'No browsable data folder';
      dataSummary.textContent = sourceText.split('/').filter(Boolean).at(-1);
      dataMetadata.textContent = study.data_mode === 'external-path' ? 'External folder · Originals kept' : !study.data_available ? 'Folder unavailable · Check the disk or link' : study.data_mode === 'local' ? 'Study data folder' : 'Linked data · Originals kept';
      guideOverview.replaceChildren();
      referenceGuide.hidden = !state.guides.length;
      if (!state.guides.length) guideOverview.appendChild(element('p', 'scpy-assistant-muted', 'No guide selected'));
      for (const guide of state.guides) {
        guideOverview.appendChild(element('p', 'scpy-guide-name', guide.title));
        const steps = element('ol', 'scpy-guide-steps');
        for (const step of guide.steps.filter(step => step.enabled)) steps.appendChild(element('li', '', step.text));
        guideOverview.appendChild(steps);
      }
      dataSummary.title = sourceText;
      dataSummary.setAttribute('aria-label', 'Data: ' + sourceText);
      contextSummary.replaceChildren(element('span', '', `${state.guides.length} active guide(s)`), element('span', '', `Source: ${sourceText}`));
      contextSummary.title = sourceText;
      contextDataset.textContent = `Dataset: ${state.datasetChoice?.source === sourcePath(source) && state.datasetVariable ? state.datasetVariable : state.datasetCandidateSource===sourcePath(source) && state.datasetCandidates?.length>1 ? `${state.datasetCandidates.length} matching datasets` : 'automatic on next message'}`;
      activeList.replaceChildren();
      for (const guide of state.guides) {
        const details = element('details','scpy-active-guide');
        details.appendChild(element('summary','',guide.title));
        for (const [label, action] of [['Move up',()=>activeGuides.move(study.folder,guide.id,-1)],['Move down',()=>activeGuides.move(study.folder,guide.id,1)],['Remove',()=>activeGuides.remove(study.folder,guide.id)]]) {
          const button=element('button','',label);button.addEventListener('click',()=>{action();renderActiveContext();});details.appendChild(button);
        }
        const drawSteps = () => {
          const container=element('div','scpy-treatment-steps');
          for (const [index,step] of guide.steps.entries()) {
            const row=element('div','scpy-treatment-step');
            const enabled=document.createElement('input');enabled.type='checkbox';enabled.checked=step.enabled;enabled.setAttribute('aria-label',`Enable step ${index+1}`);
            enabled.addEventListener('change',()=>{step.enabled=enabled.checked;activeGuides.changed(study.folder);});
            const text=document.createElement('textarea');text.rows=2;text.value=step.text;text.maxLength=2000;text.setAttribute('aria-label',`Treatment step ${index+1}`);
            text.addEventListener('input',()=>{step.text=text.value;activeGuides.changed(study.folder);});
            row.append(enabled,text);
            for (const [label,offset] of [['Up',-1],['Down',1]]) {
              const button=element('button','',label);button.addEventListener('click',()=>{
                const target=index+offset;if(target>=0&&target<guide.steps.length){[guide.steps[index],guide.steps[target]]=[guide.steps[target],guide.steps[index]];activeGuides.changed(study.folder);container.replaceWith(drawSteps());}
              });row.appendChild(button);
            }
            const remove=element('button','','Remove step');remove.disabled=guide.steps.length===1;
            remove.addEventListener('click',()=>{guide.steps.splice(index,1);activeGuides.changed(study.folder);container.replaceWith(drawSteps());});row.appendChild(remove);
            container.appendChild(row);
          }
          const add=element('button','','Add step');add.disabled=guide.steps.length>=32;
          add.addEventListener('click',()=>{guide.steps.push({text:'Describe this step before enabling it.',enabled:false});activeGuides.changed(study.folder);container.replaceWith(drawSteps());});container.appendChild(add);
          return container;
        };
        details.appendChild(drawSteps());activeList.appendChild(details);
      }
      inspectButton.disabled = busy;
    }
    const sourcePath = source => !source ? null : /^(\/|[A-Za-z]:[\\/])/.test(source.path)
      ? source.path : workspacePath ? workspacePath.replace(/[\\/]$/, '') + '/' + source.path : null;
    const chooseDataset = async candidates => {
      const picker = document.createElement('select');
      picker.setAttribute('aria-label', 'Dataset to use');
      for (const object of candidates) {
        const option = element('option', '', `${object.name} · ${object.shape.join(' × ')} · ${object.axis_units}`);
        option.value = object.name; picker.appendChild(option);
      }
      const result = await showDialog({title:'Choose the dataset to use', body:new Widget({node:picker}),
        buttons:[Dialog.cancelButton(), Dialog.okButton({label:'Use dataset'})]});
      if (!result.button.accept) throw new Error('Dataset selection cancelled. Your message was not sent.');
      return candidates.find(object => object.name === picker.value);
    };
    const updateDataset = async (study, source, manual = false) => {
      const kernel = await inspectDatasets(manager.findWidget(study.notebook), sourcePath(source));
      if (selected()?.folder !== study.folder) throw new Error('Study changed during dataset selection. Retry your message.');
      const state = activeGuides.forStudy(study.folder);
      if (manual) {
        if (kernel.status !== 'idle' || !kernel.objects.length) throw new Error('No live datasets available. Connect an idle notebook kernel first.');
        const choice = await chooseDataset(kernel.objects);
        state.datasetVariable = choice.name;
        state.datasetChoice = {source:sourcePath(source),kernel:kernel.id,name:choice.name,identity:choice.identity};
      } else {
        // Explicit choices can include datasets whose reader omitted source metadata.
        const prior = state.datasetChoice;
        const live = kernel.objects.find(object => object.name === prior?.name && object.identity === prior?.identity);
        if (prior?.source !== sourcePath(source) || prior?.kernel !== kernel.id || !live) {
          await resolveDataset(state, kernel, sourcePath(source));
        }
      }
      const current = await inspectDatasets(manager.findWidget(study.notebook), sourcePath(source));
      state.datasetCandidateSource=sourcePath(source);
      state.datasetCandidates=current.objects.filter(object=>(current.matches||[]).includes(object.name)).map(object=>object.name);
      const choice = state.datasetChoice;
      if (choice && (current.id !== kernel.id || !current.objects.some(object => object.name === choice.name && object.identity === choice.identity))) {
        state.datasetVariable = null; state.datasetChoice = null;
        if(manual)throw new Error('The dataset or kernel changed during selection. Retry your request.');
        await resolveDataset(state,current,sourcePath(source));
      }
      renderActiveContext();
      return current;
    };
    let datasetSelection = Promise.resolve();
    inspectButton.addEventListener('click',()=>run(async()=>{
      const study=selected();if(!study)return;
      const operation=updateDataset(study,selectedFile(),true);
      datasetSelection=operation.catch(()=>{});
      await operation;
    }));
    activateGuide.addEventListener('click',()=>run(async()=>{
      const study=selected(),guide=currentGuide();if(!study||!guide)return;
      const detail=await request('GET',undefined,guideEndpoint+'/'+guide.id+'?study='+encodeURIComponent(study.folder));
      if(selected()?.folder!==study.folder)return;
      activeGuides.add(study.folder,detail);status.textContent='Guide active for this study chat. Edit its steps below if needed.';
    }));
    app.commands.addCommand('scpy-assistant:active-context',{label:'Read active SpectroChemPy study context',execute:async args=>{
      const study=selected();if(!study||study.folder!==args.study)throw new Error('Select the study belonging to this chat before sending.');
      const state=activeGuides.forStudy(study.folder);
      const revision=navigation.revision;
      for(const widget of app.shell.widgets('main')){
        const context=manager.contextForWidget(widget);
        if(context?.path.startsWith(study.folder+'/guides/')&&context.model.dirty)throw new Error('Save the adapted guide or discard its edits before sending.');
      }
      await datasetSelection;
      const source=selectedFile();
      await persistence.flush(study.folder);
      const kernel=await updateDataset(study,source);
      if(JSON.stringify(selectedFile())!==JSON.stringify(source))throw new Error('Selected source changed. Retry your message.');
      if(selected()?.folder!==study.folder||revision!==navigation.revision)throw new Error('Study changed during context inspection. Retry your message.');
      return {study:study.folder,notebook:study.notebook,guides:state.guides,selected_dataset:source,dataset_variable:state.datasetVariable,kernel};
    }});
    const observedBrowsers=new WeakSet();
    const observeBrowser=browser=>{
      if(!browser?.node||observedBrowsers.has(browser))return;
      observedBrowsers.add(browser);
      browser.node.addEventListener('click',()=>queueMicrotask(()=>{selectedFile(true);renderActiveContext();}));
      browser.node.addEventListener('keyup',()=>queueMicrotask(()=>{selectedFile(true);renderActiveContext();}));
    };
    browsers.tracker.forEach(observeBrowser);
    browsers.tracker.widgetAdded.connect((_,browser)=>observeBrowser(browser));
    const run = async action => {
      if (busy) return;
      busy = true; status.dataset.error = ''; render();
      try { await action(); }
      catch (error) {status.textContent = error.message; status.dataset.error = 'true';}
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
        status.textContent = error.message; status.dataset.error = 'true';
      }
    });
    chat.addEventListener('click', () => {chatOptions.open = false; return run(async () => {
      const item = selected();
      if (item) await navigation.go(item, {notebook:true, chat:true, focus:'chat'});
    });});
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
    const createStudy = (demo = false) => run(async () => {
      const directoryEndpoint = settings.baseUrl.replace(/\/$/, '') + '/scpy-assistant/directories';
      const result = await showDialog({title: demo ? 'Create FTIR example study' : 'New SpectroChemPy study',
        body: new StudyForm(platform, path => request('POST', {path}, directoryEndpoint), defaultDataDir, demo),
        buttons: [Dialog.cancelButton(), Dialog.okButton({label: 'Create study'})], focusNodeSelector: 'input[name="title"]'});
      if (!result.button.accept) {status.textContent = summary; return;}
      status.textContent = 'Creating your study...';
      const item = await request('POST', result.value);
      await load(item.folder);
      await navigation.go(item, {notebook:true});
    });
    create.addEventListener('click', () => createStudy());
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
      if (context) activeDocumentPath = context.path;
      if (restoring || closingTabs) return;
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
    for (const [id,label,button] of [['new-study','New SpectroChemPy study',create],['refresh','Refresh SpectroChemPy studies',refresh],['open-notebook','Open study notebook',open],['copy-context','Copy study context',copyContext],['setup-chat','Set up study chat',setupChat]]) {
      const command = 'scpy-assistant:' + id;
      app.commands.addCommand(command, {label, isEnabled: () => !button.disabled, execute: () => button.click()});
      palette.addItem({command, category:'SpectroChemPy'});
    }
    app.commands.addCommand(homeCommand, {
      label: 'Return to Assistant Home',
      isVisible: () => desktop,
      execute: () => {
        if (desktop) window.location.assign(settings.baseUrl.replace(/\/$/, '') + '/scpy-assistant/desktop/home');
      },
    });
    palette.addItem({command: homeCommand, category: 'SpectroChemPy'});
    addAssistantResources(app, menu, homeCommand, () => nmr, rendermime);
    const applyDesktopSidebar = installSidebarMode(app, sections, menu, palette);
    app.shell.currentChanged.connect(() => {void updateAI().then(render);});
    const initialization = app.restored.then(async () => {
      applyDesktopSidebar();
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
    app.commands.addCommand('scpy-assistant:ready', {label: 'Wait for Assistant study restoration', execute: () => initialization});
    render();
  }
};
