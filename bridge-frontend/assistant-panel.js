import {resultSummary, selectedDiagnostics} from './result-diagnostics.js';
import {linkCell, locateCell, observeCells, scanNotebook, currentSuggestion, unlinkCell} from './workflow-cells';
import { studySelection } from './study-selection';
import { ILayoutRestorer } from '@jupyterlab/application';
import { Dialog, ICommandPalette, IMovableSectionRegistry, MainAreaWidget, showDialog } from '@jupyterlab/apputils';
import { IFileBrowserFactory } from '@jupyterlab/filebrowser';
import { IMainMenu } from '@jupyterlab/mainmenu';
import { graphView } from './trial-graph';
import { appendTrialNote, pathSummary, restoredSummary, trialNote } from './trial-notes';
import { assignmentCandidate, projectAction, restoredInputs, validProject } from './study-project';
import { ActiveGuides, blockKey, editSteps, workflowChoices, inspectDatasets, StudyContextPersistence } from './active-context';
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

// Only show catalogue hints on the original sequence. An edited step may
// have a different purpose even if it occupies the same position.
const stepTips = {
  'general-import': [
    'Check the instrument and file format. Keep the original dataset available for comparison.',
    'Display the dataset in the notebook. What does each axis represent? Check its units, range and masked values.',
    'Label the axes with physical units. Zoom in on the region you want to compare and check that peaks are visible.',
    'Keep the raw file intact. Record the source, reader and parameters alongside the saved copy.'
  ],
  'general-baseline': [
    'Inspect several spectra. Does the drift change across the series?',
    'Check that your background regions avoid the bands you want to measure.',
    'Keep the fitted baseline so you can inspect it separately.',
    'Look for distorted peaks or systematic residuals in the background regions.'
  ],
  'general-integrate': [
    'Check the axis direction, units and number of points inside each interval.',
    'Inspect the baseline at both ends of each band.',
    'Check the sign and units of the area on one spectrum before processing the series.',
    'Check that each area is paired with the right sample or experimental coordinate.'
  ],
  'general-preprocess': [
    'Choose representative spectra, including any unusual samples.',
    'Identify the variation you want to reduce and the signal you need to preserve.',
    'Check whether the window is expressed in data points or physical units.',
    'Overlay the results on the original scale and inspect weak bands as well as strong ones.'
  ],
  'general-save': [
    'Choose a distinct name for each output and keep the original files intact.',
    'Record the parameters and input files needed to reproduce the result.',
    'Use a separate session so the check cannot reuse an object already in memory.',
    'Compare the shape, axes, masks and a few representative values with the original result.'
  ]
};

const assistantIcon = new LabIcon({
  name: 'scpy-assistant:studies',
  svgstr: '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path class="jp-icon3" fill="#616161" d="M3 3h18v2H5v14h16v2H3z"/><path class="jp-icon3" fill="none" stroke="#616161" stroke-width="2" stroke-linejoin="round" d="M6 15h3l2-8 3 10 2-5h5"/></svg>'
});

class StudyForm extends Widget {
  constructor(platform, browseDirectories, readDefault, demo) {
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
    this.data.value = '';
    this.data.placeholder = platform === 'nt' ? 'D:\\Measurements (optional)' : '/path/to/measurements (optional)';
    field('Existing data folder on the Jupyter server (optional)', this.data);
    const browse = element('button', '', 'Browse...'); browse.type = 'button';
    this.node.appendChild(browse);
    const info = element('p','scpy-assistant-muted','Reading the default data folder…');
    this.node.appendChild(info);
    // A slow first scientific import must never block study navigation
    // or overwrite a path that the researcher edited or cleared.
    let edited = false;
    this.data.addEventListener('input',()=>{edited=true;info.hidden=true;});
    readDefault().then(value=>{
      if (this.isDisposed || edited || this.data.value) return;
      this.data.value = value || '';
      this.link.disabled = !this.data.value.trim();
      info.textContent = value ? 'Prefilled from SpectroChemPy preferences.datadir. Choose another folder below if needed.' : '';
    }).catch(()=>{if (!this.isDisposed) info.textContent='Default data folder unavailable. Choose a folder if needed.';});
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
    homeButton.title = 'Return to Assistant Home. Open notebooks stay available.';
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
    const copyContext = element('button', '', 'Copy study context');
    notes.classList.add('scpy-quiet');
    notes.textContent = 'Study notes';
    const dataTitle = element('h3', '', 'Data');
    const dataSummary = element('p', 'scpy-data-summary');
    const dataMetadata = element('p', 'scpy-data-metadata');
    card.append(notes, dataTitle, dataSummary, dataMetadata, data);
    const more = element('details', 'scpy-study-more');
    const moreLabel = element('summary', '', 'Study tools');
    moreLabel.title = 'Open the notebook or copy study context.';
    more.append(moreLabel, open, controls, copyContext);
    notes.after(more);
    if (!desktop) panel.node.insertBefore(controls, label);
    for (const [button, hint] of [
      [create, 'Create a study with a minimal notebook and separate study notes.'],
      [refresh, 'Refresh the study list without changing notebooks or data.'],
      [open, 'Open or reveal this study’s notebook without running any cells.'],
      [notes, 'Open this study’s notes, decisions and construction history.'],
      [data, 'Browse the study’s data folder without loading data. Select a file or folder to include it in the study context.'],
      [copyContext, 'Copy study context for an external agent.']
    ]) button.title = hint;
    const studyBody = element('div', 'scpy-assistant-study-body');
    studyBody.append(card);
    const guideSection = element('section', 'scpy-panel-guides');
    const targetCard = element('div', 'scpy-workflow-path');
    const views = element('div', 'scpy-study-views');
    views.setAttribute('role','group');
    views.setAttribute('aria-label','Study view');
    const workflowView = element('button','','Workflow');
    const projectView = element('button','','Project');
    views.append(workflowView, projectView);
    const projectCard = element('section','scpy-project');
    const projectList = element('div','scpy-project-list');
    const saveDataset = element('button','scpy-quiet','+ Save datasets…');
    const projectNotice = element('p','scpy-assistant-muted');
    projectNotice.setAttribute('role','status');
    const genealogy = element('button','scpy-quiet','Trial history…');
    genealogy.title = 'Explore the trial graph, inputs and saved results';
    projectCard.append(saveDataset, genealogy, projectNotice, projectList);
    genealogy.onclick = async () => {
      const study = selected();
      const index = study?.project;
      if (busy || !validProject(index) || !index?.trials?.length) return;
      let requested, journal;
      const body = new Widget({node:graphView(index,key => {
        requested = key;
        historyDialog.reject();
      },{
        language:study.language,
        note:d => {journal=d; historyDialog.reject();},
        save:async values=>{
          if (selected() !== study || study.project !== index || !study.project_token) {
            throw new Error('Refresh the study before saving a decision.');
          }
          const result = await request('POST',{...values,study:study.folder,study_id:study.study_id,
            token:study.project_token},settings.baseUrl.replace(/\/$/,'') + '/scpy-assistant/decisions');
          index.decisions = result.decisions;
          study.project_token = result.project_token;
        }
      })});
      // The embedded decision form validates its own submit. History navigation
      // must still close immediately after an incomplete form is discarded.
      const historyDialog = new Dialog({title:'Trial history · ' + study.title,body,
        buttons:[Dialog.cancelButton({label:'Close'})]});
      historyDialog.node.addEventListener('keydown',event=>{
        if (event.key !== 'Enter') return;
        // JupyterLab treats Enter on inputs and selects as the default dialog
        // action. Leave native keyboard selection available inside the form.
        if (event.target instanceof HTMLSelectElement) event.stopImmediatePropagation();
        if (event.target instanceof HTMLInputElement) {
          event.stopImmediatePropagation();
          event.preventDefault();
        }
      },true);
      await historyDialog.launch();
      if (journal && selected() === study) await run(() => addNote(study,journal,true));
      if (requested && selected() === study && study.project === index) {
        await transfer(study,requested);
      }
    };
    const projectViews = new Set();
    const messages = new WeakMap();
    workflowView.onclick = () => { projectViews.delete(selected().folder); render(); };
    projectView.onclick = () => { projectViews.add(selected().folder); render(); };
    const blocks = element('div', 'scpy-workflow-blocks');
    const addMethod = element('button', 'scpy-quiet', '+ Add method…');
    const hint = element('p', 'scpy-assistant-muted');
    const cellContext = element('div','scpy-cell-context');
    const suggestions = element('div','');
    const analyze = element('button','scpy-quiet','Analyze notebook');
    const tools = element('div','scpy-method-actions');
    tools.append(addMethod,analyze);
    targetCard.append(cellContext,suggestions,hint,tools,blocks);
    guideSection.append(views, targetCard, projectCard);
    guideSection.appendChild(element('p','scpy-assistant-muted scpy-experimental','Experimental'));
    panel.node.append(studyBody, guideSection);
    const guideChooser = element('section', 'scpy-guide-chooser');
    const guideLabel = element('label', 'scpy-study-field', 'Method');
    const guides = document.createElement('select');
    guides.setAttribute('aria-label', 'Method');
    guideLabel.appendChild(guides);
    const custom = document.createElement('input');
    custom.placeholder = 'Describe a step, e.g. estimate profiles with SIMPLISMA';
    custom.maxLength = 2000;
    custom.setAttribute('aria-label', 'Custom step');
    guideLabel.appendChild(custom);
    const guideCard = element('div', 'scpy-assistant-card');
    const activeGuides = new ActiveGuides((study,state)=>persistence.changed(study,state));
    const contextDataset = element('span', '', 'Dataset: automatic on next message');
    const contextSaveStatus = element('p','scpy-context-save');
    contextSaveStatus.setAttribute('role','status');
    panel.node.appendChild(contextSaveStatus);
    const activeList = element('div', 'scpy-active-guides');
    const inspectButton = element('button', 'scpy-context-change', 'Change…');
    inspectButton.title = 'Choose a dataset already loaded in this notebook’s kernel.';
    inspectButton.setAttribute('aria-label', 'Change loaded dataset');
    const datasetRow = element('div', 'scpy-context-dataset');
    datasetRow.append(contextDataset, inspectButton);
    const datasetOptions = element('details','scpy-study-more');
    datasetOptions.append(element('summary','','Active context'), datasetRow);
    data.after(datasetOptions);
    const activateGuide = element('button', 'scpy-assistant-primary', 'Add to workflow');
    const guideGoal = element('p', 'scpy-assistant-muted');
    const validation = element('p', 'scpy-guide-validation', 'Sources checked · Not executed');
    const prerequisite = element('p', 'scpy-assistant-muted');
    const viewGuide = element('button', '', 'Open guide');
    const copyRequest = element('button', '', 'Copy request');
    const adaptGuide = element('button', '', 'Adapt in study');
    guideCard.append(guideGoal, validation, prerequisite, activateGuide, viewGuide, adaptGuide, copyRequest);
    guideChooser.append(guideLabel, guideCard, activeList);
    for (const [button, hint] of [
      [activateGuide, 'Include this guide and its editable steps in the study context.'],
      [viewGuide, 'Read the selected guide without sending it to the agent.'],
      [copyRequest, 'Copy a guide request for an external AI client.'],
      [adaptGuide, 'Create or open a study-specific guide copy without changing the catalogue.']
    ]) button.title = hint;
    let guideInventory = [];
    let targets = {};
    let dialog = null;
    let editing = null;
    let dialogStudy = null;
    const expanded = new WeakSet();
    const methodName = guide => ({
      'general-pca':'PCA', 'general-pls':'PLS', 'general-mcr':'MCR-ALS',
      'nmr-open':'NMR · Open and inspect', 'nmr-fid1d':'1D NMR · Process FID', 'nmr-2d':'2D NMR',
      'custom':'Custom method'
    })[guide.id] || guide.title;

    const showMethod = async (block = null) => {
      if (dialog || busy) return;
      editing = block;
      dialogStudy = selected()?.folder;
      guides.value = block?.id || '';
      guideLabel.hidden = !!block;
      custom.value = '';
      render();
      const body = new Widget({node:element('div', 'scpy-guide-dialog')});
      body.node.appendChild(guideChooser);
      dialog = new Dialog({title:block ? methodName(block) : 'Add method', body,
        buttons:[Dialog.okButton({label:block ? 'Done' : 'Close'})]});
      try { await dialog.launch(); }
      finally {
        guideChooser.remove();
        dialog = editing = dialogStudy = null;
        render();
      }
    };
    addMethod.onclick = () => showMethod();

    const addNote = async (study,trial,decision=false) => {
      const editor = await app.commands.execute('docmanager:open',{path:study.notes,factory:'Editor'});
      await editor.context.ready;
      const current = (await request()).studies.find(item => item.folder === study.folder);
      const saved = validProject(current?.project) && (decision
        ? current.project.decisions?.find(item => item.id === trial.id && item.revision === trial.revision)
        : current.project.trials?.find(item => item.id === trial.id));
      if (selected() !== study || current?.study_id !== study.study_id || current.notes !== study.notes ||
          editor.isDisposed || editor.context.path !== study.notes || JSON.stringify(saved) !== JSON.stringify(trial)) {
        throw new Error('Study or entry changed. Refresh before adding notes.');
      }
      const model = editor.context.model;
      if (model.readOnly || !model.sharedModel?.updateSource) throw new Error('Open editable study notes first.');
      const added = appendTrialNote(model.sharedModel,trial,study.language,decision);
      if (!added) await showDialog({title:'Entry already in study notes',
        body:'The existing entry was left unchanged.',buttons:[Dialog.okButton({label:'OK'})]});
    };
    const trialButton = (study, trial, caption) => {
      const button = element('button','scpy-quiet scpy-trial-button',caption);
      button.disabled = busy;
      button.onclick = () => run(async () => {
        if (selected() !== study) return;
        const body = new Widget({node:element('div','scpy-trial-preview')});
        body.node.appendChild(element('p','scpy-assistant-muted',
          'Review this entry before adding it to the open study notes. Your draft will be preserved. JupyterLab autosave applies.'));
        const preview = element('div','');
        for (const [title,value] of [
          ['Focus at save',trial.workflow?.step],
          ['Confirmed restored inputs', restoredSummary(trial)],
          ['Linked cells', trial.cell_paths && pathSummary(trial.cell_paths)],
          ['Linked cell', trial.cell && '[' + trial.cell.execution + '] · ' + trial.cell.id],
          ['Declared inputs',Object.keys(trial.inputs).join(', ')],
          ['Declared parameters',trial.parameters],
          ['Saved outputs',Object.keys(trial.outputs).join(', ')],
          ['Matched diagnostics',resultSummary(trial,true)],
          ['Reported diagnostics',trial.diagnostics],
          ['Observation',trial.observation],
          ['Saved',new Date(trial.saved).toLocaleString()],
          ['Project revision',trial.path],
          ['SpectroChemPy',trial.spectrochempy]
        ]) {
          if (value) preview.append(element('strong','',title),element('p','',value));
        }
        const markdown = element('details','');
        markdown.append(element('summary','','Preview Markdown'),element('pre','',trialNote(trial,study.language)));
        body.node.append(preview,markdown);
        const answer = await showDialog({title:trial.label, body,
          buttons:[Dialog.cancelButton({label:'Close'}),Dialog.okButton({label:'Add to study notes'})]});
        if (!answer.button.accept || selected() !== study) return;
        await addNote(study,trial);
      });
      return button;
    };
    let observedNotebook, stopObserving;
    const activeNotebook = study => {
      const widget = app.shell.currentWidget;
      const path = widget && manager.contextForWidget(widget)?.path;
      const info = studySelection(study,widget,path,window.scpyDesktopNotebookStudies?.get(widget));
      return info.status === 'selected' && info.active_notebook === study?.notebook ? widget.content : null;
    };
    const observeNotebook = notebook => {
      if (observedNotebook === notebook) return;
      stopObserving?.();
      observedNotebook = notebook;
      stopObserving = notebook && observeCells(notebook, () => {
        if (!dialog && !busy && !closingTabs && !restoring && !targetCard.hidden) renderActiveContext();
      });
    };
    panel.disposed.connect(() => observeNotebook(null));
    const showCell = (study,id) => run(async () => {
      if (selected() !== study) return;
      if (!activeNotebook(study)) await navigation.go(study,{notebook:true});
      const notebook = selected() === study && activeNotebook(study);
      const index = locateCell(notebook,id);
      if (index < 0) throw new Error('Cannot locate a unique linked cell in the study notebook.');
      notebook.activeCellIndex = index;
      await notebook.scrollToItem(index,'center');
    });
    const renderCell = (study,state,notebook,locked) => {
      cellContext.replaceChildren();
      const cell = notebook?.activeCell?.model;
      const position = locateCell(notebook,cell?.id);
      if (position < 0) return;
      const forCell = callback => {
        if (selected() !== study || activeNotebook(study)?.activeCell?.model !== cell ||
            locateCell(notebook,cell.id) < 0 || busy) return;
        callback();
        renderWorkflow(study,state);
        blocks.querySelector('button[aria-pressed="true"]')?.focus();
      };
      const entry = (text,callback) => {
        const button = element('button','scpy-quiet',text);
        button.disabled = locked;
        button.onclick = () => forCell(callback);
        cellContext.appendChild(button);
      };
      const heading = element('strong','',`Cell ${position+1} · ${cell.type === 'markdown' ? 'Markdown' : cell.type}`);
      const steps = state.guides.map(block => workflowChoices(block,guideInventory.find(g=>g.id===block.id),targets));
      state.guides.forEach((block,i) => {
        for (const [key,step] of steps[i].choices) {
          if (!block.cell_links?.[key]?.includes(cell.id)) continue;
          entry(`Show step · ${i+1}. ${methodName(block)} · ${step.label}`,()=>{
            expanded.add(block);
            activeGuides.focus(study.folder,block,key);
          });
        }
      });
      if (cellContext.childElementCount) {
        heading.textContent += ' · Linked';
        cellContext.prepend(heading);
      }
    };
    let scanGeneration = 0;
    const review = new WeakMap();
    const renderSuggestions = async (study,state,notebook,locked,rescan=false) => {
      const generation = ++scanGeneration;
      suggestions.hidden = true;
      analyze.disabled = locked || !notebook;
      analyze.title = notebook ? 'Review code locally without running it.' : 'Open the study notebook first.';
      if (!notebook) return;
      const view = review.get(notebook) || {limit:5,open:true};
      review.set(notebook,view);
      analyze.onclick = () => {
        view.open = true;
        view.limit = 5;
        void renderSuggestions(study,state,notebook,false,true);
      };
      const valid = () => generation === scanGeneration && selected() === study && activeNotebook(study) === notebook;
      let rows;
      try {
        rows = await scanNotebook(notebook,state.ignored,rescan);
      } catch {
        if (valid()) {
          suggestions.hidden = false;
          suggestions.textContent = 'Code suggestions unavailable. Link cells manually.';
        }
        return;
      }
      if (!valid()) return;
      const matches = [];
      for (const row of rows) {
        const {guide,target,id} = row;
        const source = guideInventory.find(g=>g.id===guide);
        const instances = state.guides.filter(block=>block.id===guide);
        if (!source || instances.length>1 || (!instances.length && state.guides.length>=8)) continue;
        const block = instances[0];
        const ids = block?.cell_links?.[target] || [];
        if (ids.includes(id) || ids.length>=32) continue;
        const plan = workflowChoices(block || {id:guide,steps:source.steps.map(text=>({text,enabled:true}))},source,targets);
        const step = plan.choices.find(([key])=>key===target)?.[1];
        if (plan.original && step) matches.push({row,block,source,step});
      }
      suggestions.replaceChildren();
      suggestions.hidden = !matches.length && !rescan;
      if (suggestions.hidden) return;
      const details = element('details','scpy-suggestions');
      details.open = view.open;
      details.ontoggle = () => {if (details.isConnected) view.open = details.open;};
      details.append(element('summary','', 'Suggested steps ('+matches.length+')'),
        element('div','scpy-assistant-muted',matches.length ? 'Detected in code · Execution not checked' :
          'No new links detected. You can still link cells manually.'));
      for (const {row,block,source,step} of matches.slice(0,view.limit)) {
        const card = element('div','scpy-suggestion');
        const go = element('button','scpy-quiet','Cell '+(row.index+1));
        go.onclick = () => showCell(study,row.id);
        const actions = element('div','scpy-method-actions');
        const accept = element('button','scpy-quiet',block ? 'Link' : 'Add & link');
        const ignore = element('button','scpy-quiet','Ignore');
        go.disabled = accept.disabled = ignore.disabled = locked;
        const apply = callback => {
          if (!valid() || busy || locked) return;
          if (currentSuggestion(notebook,row)) callback();
          renderWorkflow(study,state);
        };
        accept.onclick = () => apply(()=>{
          const linked = block || activeGuides.append(study.folder,source);
          if (!linkCell(linked,row.target,row.id)) return;
          expanded.add(linked);
          if (linked.target === row.target) activeGuides.changed(study.folder);
          else activeGuides.focus(study.folder,linked,row.target);
        });
        ignore.onclick = () => apply(()=>{
          state.ignored = [...(state.ignored || []),row.key].slice(-256);
          activeGuides.changed(study.folder);
        });
        actions.append(go,accept,ignore);
        card.append(element('strong','',methodName(source)),element('div','',step.label),element('code','',row.call),actions);
        details.append(card);
      }
      if (matches.length>view.limit) {
        const more = element('button','scpy-quiet','Show more');
        more.onclick = () => {view.limit+=10; void renderSuggestions(study,state,notebook,locked);};
        details.append(more);
      }
      suggestions.append(details);
      if (rescan) details.scrollIntoView({block:'nearest'});
    };
    const renderWorkflow = (study, state) => {
      const locked = busy || !persistence.entries.get(study.folder)?.loaded;
      const trials = validProject(study.project) ? study.project.trials || [] : [];
      const notebook = activeNotebook(study);
      observeNotebook(notebook);
      renderCell(study,state,notebook,locked);
      void renderSuggestions(study,state,notebook,locked);
      const full = state.guides.length >= 8;
      addMethod.disabled = locked || full;
      hint.hidden = !!state.guides.length && !full;
      hint.textContent = full ? 'Eight methods added. Edit a method to add more steps.'
        : 'Combine methods or add your own step. Nothing runs automatically.';
      blocks.replaceChildren();
      for (const [position, block] of state.guides.entries()) {
        const method = element('details', 'scpy-method');
        method.open = expanded.has(block) || !!block.target;
        method.ontoggle = () => {
          if (!method.isConnected) return;
          if (method.open) expanded.add(block);
          else expanded.delete(block);
        };
        const heading = element('summary', '', `${position+1}. ${methodName(block)}`);
        if (block.target) heading.classList.add('scpy-focused');
        const list = element('div', 'scpy-workflow-steps');
        list.setAttribute('role','group');
        list.setAttribute('aria-label', methodName(block));
        const source = guideInventory.find(item => item.id === block.id);
        const {original,choices} = workflowChoices(block,source,targets);
        const history = trials.filter(t => t.workflow?.id === block.id &&
          (t.workflow.instance || null) === (block.instance || null)).reverse();
        const choose = key => {
          expanded.add(block);
          if (key) activeGuides.focus(study.folder, block, key);
          else activeGuides.clearTarget(study.folder);
          renderWorkflow(study, state);
          blocks.children[position].querySelector(key ? `button[value="${key}"]` : 'summary')?.focus();
        };
        const currentLabel = choices.find(([key]) => key === block.target)?.[1].label;
        const linked = trial => !!currentLabel && trial.workflow.target === block.target &&
          trial.workflow.step === currentLabel;
        const marked = choices.filter(([key]) => block.progress?.[key] === 'done').length;
        if (marked) heading.appendChild(element('span','scpy-step-count', ` · ${marked} done`));
        if (choices.length && !block.target) {
          list.appendChild(element('div','scpy-assistant-muted','Select a step for guidance. No cells will run.'));
        }
        for (const [i, [key, step]] of choices.entries()) {
          const active = block.target === key;
          const button = element('button', '', step.label);
          button.value = key;
          button.disabled = locked;
          button.setAttribute('aria-pressed', String(active));
          button.title = active ? 'Deselect this step' : 'Set the current step without running cells.';
          button.onclick = () => choose(active ? null : key);
          const count = block.cell_links?.[key]?.length;
          if (count && !active) button.appendChild(element('span','scpy-step-mark',count + (count===1?' cell':' cells')));
          const mark = block.progress?.[key];
          if (mark && !active) button.appendChild(element('span','scpy-step-mark',mark === 'done' ? '✓ Done' : 'Skipped'));
          list.appendChild(button);
          if (!active) continue;
          const detail = element('div','scpy-step-detail');
          const line = element('label','scpy-step-line', 'Current step');
          const progress = element('select','');
          progress.setAttribute('aria-label','Step status');
          for (const [value,label] of [['','To do'],['done','Done'],['skipped','Skipped']]) {
            progress.appendChild(new Option(label,value));
          }
          progress.value = mark || '';
          progress.disabled = locked;
          progress.onchange = () => {
            block.progress ||= {};
            if (progress.value) block.progress[key] = progress.value;
            else delete block.progress[key];
            activeGuides.changed(study.folder);
            renderWorkflow(study,state);
            blocks.children[position].querySelector('.scpy-step-line select')?.focus();
          };
          line.appendChild(progress);
          detail.appendChild(line);
          const tip = step.requires || (original && stepTips[block.id]?.[i]);
          if (tip) detail.appendChild(element('div','scpy-step-tip',tip));
          detail.appendChild(element('div','scpy-assistant-muted',
            'New trials will link to this step. No cells run when you select it.'));
          const links = element('div','scpy-method-actions');
          if (source && block.id !== 'custom') {
            const read = element('button','scpy-quiet','Open guide');
            read.disabled = locked;
            read.onclick = () => openReference(block.id);
            links.appendChild(read);
          }
          if (choices[i+1]) {
            const next = element('button','scpy-quiet','Next step →');
            next.title = 'Move on without changing the status of this step.';
            next.disabled = locked;
            next.onclick = () => choose(choices[i+1][0]);
            links.appendChild(next);
          }
          detail.appendChild(links);
          const ids = block.cell_links?.[key] || [];
          const activeId = notebook?.activeCell?.model?.id;
          const activeIndex = locateCell(notebook,activeId);
          if (activeIndex >= 0 && !ids.includes(activeId)) {
            const attach = element('button','scpy-quiet',ids.length >= 32 ? '32 cells linked' : `Link current cell (${activeIndex+1})`);
            attach.title = 'Save a bookmark to the active notebook cell. No code is run or copied.';
            attach.disabled = locked || ids.length >= 32;
            attach.onclick = () => {
              if (selected() !== study || activeNotebook(study)?.activeCell?.model?.id !== activeId ||
                  locateCell(notebook,activeId) < 0 || !linkCell(block,key,activeId)) return;
              activeGuides.changed(study.folder);
              renderWorkflow(study,state);
            };
            detail.appendChild(attach);
          }
          for (const id of ids) {
            const index = locateCell(notebook,id);
            const row = element('div','scpy-method-actions');
            const caption = index >= 0 ? `Go to cell ${index+1}` : notebook ? 'Cell missing or ambiguous' : 'Open linked cell';
            const go = element('button','scpy-quiet',caption);
            go.disabled = locked || (!!notebook && index < 0);
            go.onclick = () => showCell(study,id);
            const remove = element('button','scpy-quiet','Unlink');
            remove.title = 'Remove this bookmark and keep the notebook cell.';
            remove.disabled = locked;
            remove.onclick = () => {
              unlinkCell(block,key,id);
              activeGuides.changed(study.folder);
              renderWorkflow(study,state);
            };
            row.append(go,remove);
            detail.appendChild(row);
          }

          for (const trial of history) {
            if (linked(trial)) {
              detail.appendChild(trialButton(study,trial,'Trial · ' + trial.label));
            }
          }
          list.appendChild(detail);
        }
        method.append(heading, list);
        if (!choices.length) method.appendChild(element('p','scpy-assistant-muted','All steps disabled.'));
        const check = source?.prerequisites;
        if (check?.reason && check.state !== 'detected') method.appendChild(element('p','scpy-assistant-muted',check.reason));
        const actions = element('div','scpy-method-actions');
        const edit = element('button','scpy-quiet','Edit method…');
        edit.disabled = locked;
        edit.onclick = () => showMethod(block);
        actions.appendChild(edit);
        if (block.target) {
          const clear = element('button','scpy-quiet','Deselect step');
          clear.disabled = locked;
          clear.onclick = () => choose(null);
          actions.appendChild(clear);
        }
        method.appendChild(actions);
        const others = history.filter(t => !linked(t));
        if (others.length) {
          const previous = element('details','scpy-method-history');
          previous.appendChild(element('summary','',block.target ? 'Other trials' : 'Method trials'));
          for (const trial of others) previous.appendChild(trialButton(study,trial,'Trial · ' + trial.label));
          method.appendChild(previous);
        }
        blocks.appendChild(method);
      }
    };
    const guideEndpoint = settings.baseUrl.replace(/\/$/, '') + '/scpy-assistant/guides';
    const currentGuide = () => guideInventory.find(item => item.id === guides.value);
    const renderGuide = () => {
      const guide = currentGuide();
      const free = guides.value === 'custom';
      custom.hidden = !free || !!editing;
      guideCard.hidden = !guide && (!free || !!editing);
      for (const control of [viewGuide, copyRequest, adaptGuide, validation, prerequisite]) control.hidden = free;
      guideGoal.textContent = guide ? guide.goal : '';
      validation.textContent = guide ? `${guide.status === 'source_checked' ? 'Sources checked' : 'Source check: ' + guide.status} · ${guide.execution_status === 'not_run' ? 'Not executed in this delivery' : 'Execution status: ' + guide.execution_status}` : '';
      prerequisite.textContent = guide ? 'Workspace check: ' + guide.prerequisites.reason : '';
      prerequisite.dataset.state = guide?.prerequisites.state || '';
      viewGuide.disabled = copyRequest.disabled = !guide || busy;
      const repeated = guide && selected() && activeGuides.forStudy(selected().folder).guides.some(item => item.id === guide.id);
      activateGuide.hidden = !!editing;
      activateGuide.disabled = !(guide || (free && custom.value.trim())) || !selected() || busy;
      activateGuide.textContent = repeated ? 'Add another occurrence' : 'Add to workflow';
      adaptGuide.disabled = !guide || !selected() || busy;
      guides.disabled = busy;
    };
    const populateGuides = () => {
      guides.replaceChildren(new Option('Choose a method…', ''));
      const analysis = new Set(['general-pca','general-mcr','general-pls']);
      for (const [domain, title] of [['general','General spectroscopy'],['analysis','Chemometrics'],['nmr','NMR'],['iris','IRIS']]) {
        const group = document.createElement('optgroup');
        group.label = title;
        for (const item of guideInventory) {
          if ((analysis.has(item.id) ? 'analysis' : item.domain) === domain) {
            group.appendChild(new Option(methodName(item), item.id));
          }
        }
        if (group.childElementCount) guides.appendChild(group);
      }
      guides.add(new Option('Custom step…','custom'));
    };
    guides.addEventListener('change', renderGuide);
    custom.addEventListener('input', renderGuide);

    let inventory = [];
    let activeDocumentPath = '';
    let restoring = true;
    let navigation;
    let closingTabs = 0;
    let mainWasInert = false;
    let lastStudyMain = null;
    let platform = 'posix';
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
      copyContext.disabled = !item || busy;
      renderActiveContext();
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
    const contextEndpoint = settings.baseUrl.replace(/\/$/, '') + '/scpy-assistant/active-context';
    const persistence = new StudyContextPersistence(
      study=>request('GET',undefined,contextEndpoint+'?study='+encodeURIComponent(study)),
      (study,value)=>request('PUT',{study,...value},contextEndpoint,{keepalive:true}),
      (study,entry)=>{if(selected()?.folder===study){contextSaveStatus.textContent=entry.message;contextSaveStatus.dataset.state=entry.error?'missing':'';}}
    );
    window.addEventListener('pagehide',()=>{persistence.flushAll();});
    const load = async preferred => {
      const result = await request('GET',undefined,endpoint+'?data_dir=0');
      const currentContext = app.shell.currentWidget && manager.contextForWidget(app.shell.currentWidget);
      const visibleContext = [...app.shell.widgets('main')].filter(widget => widget.isVisible)
        .map(widget => manager.contextForWidget(widget)).find(context => context);
      const activePath = currentContext?.path || activeDocumentPath || visibleContext?.path;
      const activeStudy = activePath && result.studies.find(item => activePath.startsWith(item.folder + '/'));
      const previous = preferred || activeStudy?.folder || select.value;
      inventory = result.studies; platform = result.platform;
      await Promise.all(inventory.map(item=>persistence.load(item.folder,activeGuides.forStudy(item.folder))));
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
      targets = Object.assign({}, ...Object.values(catalogue.workflows || {}));
      // Startup documents may finish opening while catalogue/context requests run.
      // Re-read the visible document after those awaits rather than keeping a stale first study.
      const latestContext = app.shell.currentWidget && manager.contextForWidget(app.shell.currentWidget);
      const visiblePaths = [...app.shell.widgets('main')].filter(widget => widget.isVisible).map(widget => manager.contextForWidget(widget)?.path);
      const latestStudy = !preferred && studyFromStartup(inventory, [latestContext?.path, activeDocumentPath, ...visiblePaths], window.location.pathname);
      if (latestStudy) select.value = latestStudy.folder;
      populateGuides();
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
      if (dialog && study?.folder !== dialogStudy) dialog.resolve(0);
      guideSection.hidden = datasetOptions.hidden = !study;
      if (!study || projectViews.has(study.folder)) observeNotebook(null);
      if (!study) return;
      const state = activeGuides.forStudy(study.folder);
      const saved=persistence.entries.get(study.folder);
      contextSaveStatus.textContent=saved?.message || "Loading saved context…";
      contextSaveStatus.dataset.state=saved?.error?"missing":"";
      const source = selectedFile();
      const sourceText = source?.path || study.data || 'No browsable data folder';
      dataSummary.textContent = sourceText.split('/').filter(Boolean).at(-1);
      dataMetadata.textContent = study.data_mode === 'external-path' ? 'External folder · Originals kept' : !study.data_available ? 'Folder unavailable · Check the disk or link' : study.data_mode === 'local' ? 'Study data folder' : 'Linked data · Originals kept';
      dataSummary.title = sourceText;
      dataSummary.setAttribute('aria-label', 'Data: ' + sourceText);
      const showProject = projectViews.has(study.folder);
      workflowView.setAttribute('aria-pressed',String(!showProject));
      projectView.setAttribute('aria-pressed',String(showProject));
      targetCard.hidden = showProject;
      projectCard.hidden = !showProject;
      if (showProject) renderProject(study);
      else renderWorkflow(study, state);
      const chosenDataset = state.datasetChoice?.source === sourcePath(source) && state.datasetVariable;
      contextDataset.textContent = `Dataset: ${chosenDataset || 'No dataset selected'}`;
      activeList.replaceChildren();
      if (editing && state.guides.includes(editing)) {
        const guide = editing;
        const details = element('div','scpy-active-guide');
        const position = state.guides.indexOf(guide);
        details.appendChild(element('p','',`Method ${position+1} of ${state.guides.length} · Changes are saved automatically.`));
        for (const [label, offset] of [['Move up',-1],['Move down',1]]) {
          const button = element('button','',label);
          button.disabled = position+offset < 0 || position+offset >= state.guides.length;
          button.onclick = () => {
            activeGuides.move(study.folder,blockKey(guide),offset);
            renderActiveContext();
          };
          details.appendChild(button);
        }
        const removeMethod = element('button','','Remove method');
        removeMethod.onclick = () => {
          if (removeMethod.textContent === 'Remove method') {
            removeMethod.textContent = 'Confirm removal including edited steps';
            return;
          }
          activeGuides.remove(study.folder,blockKey(guide));
          dialog.resolve(0);
        };
        details.appendChild(removeMethod);
        // Analysis shortcuts correspond one-to-one to catalogue steps. On the first
        // edit, follow that step through subsequent moves, removals and disabling.
        const changeSteps = edit => {
          if (guide.id.startsWith('general-') && (targets[guide.target] || guide.progress || guide.cell_links)) {
            const keys = Object.keys(targets).filter(key => targets[key].guide === guide.id);
            const source = guideInventory.find(item => item.id === guide.id);
            if (source && guide.steps.length === source.steps.length &&
                guide.steps.every((step,i) => step.enabled && step.text === source.steps[i])) {
              if (targets[guide.target]) guide.target = `step-${keys.indexOf(guide.target)}`;
              keys.forEach((key,i) => {
                for (const map of [guide.progress,guide.cell_links]) {
                  if (!map?.[key]) continue;
                  map[`step-${i}`] = map[key];
                  delete map[key];
                }
              });
            }
          }
          editSteps(guide,edit);
          activeGuides.changed(study.folder);
        };
        const drawSteps = () => {
          const container=element('div','scpy-treatment-steps');
          for (const [index,step] of guide.steps.entries()) {
            const row=element('div','scpy-treatment-step');
            const enabled=document.createElement('input');enabled.type='checkbox';enabled.checked=step.enabled;enabled.setAttribute('aria-label',`Enable step ${index+1}`);
            enabled.addEventListener('change',()=>{changeSteps(()=>{step.enabled=enabled.checked;});});
            const text=document.createElement('textarea');text.rows=2;text.value=step.text;text.maxLength=2000;text.setAttribute('aria-label',`Treatment step ${index+1}`);
            text.addEventListener('input',()=>{changeSteps(()=>{step.text=text.value;});});
            row.append(enabled,text);
            for (const [label,offset] of [['Up',-1],['Down',1]]) {
              const button=element('button','',label);button.addEventListener('click',()=>{
                const target=index+offset;if(target>=0&&target<guide.steps.length){changeSteps(steps=>{[steps[index],steps[target]]=[steps[target],steps[index]];});container.replaceWith(drawSteps());}
              });row.appendChild(button);
            }
            const remove=element('button','','Remove step');remove.disabled=guide.steps.length===1;
            remove.addEventListener('click',()=>{changeSteps(steps=>steps.splice(index,1));container.replaceWith(drawSteps());});row.appendChild(remove);
            container.appendChild(row);
          }
          const add=element('button','','Add step');add.disabled=guide.steps.length>=32;
          add.addEventListener('click',()=>{changeSteps(steps=>steps.push({text:'Describe this step before enabling it.',enabled:false}));container.replaceWith(drawSteps());});container.appendChild(add);
          return container;
        };
        details.appendChild(drawSteps());activeList.appendChild(details);
      }
      inspectButton.disabled = busy;
    }
    const sourcePath = source => !source ? null : /^(\/|[A-Za-z]:[\\/])/.test(source.path)
      ? source.path : workspacePath ? workspacePath.replace(/[\\/]$/, '') + '/' + source.path : null;
    const renderProject = study => {
      const index = study.project;
      saveDataset.disabled = busy || !study.study_id || !persistence.entries.get(study.folder)?.loaded;
      genealogy.hidden = true;
      genealogy.disabled = busy;
      projectList.replaceChildren();
      projectNotice.textContent = messages.get(study) || (index
        ? 'Saved copies · Load checks the file and creates a new variable.'
        : 'Save a copy of a live dataset to reuse after restarting the notebook.');
      if (index == null) return;
      if (!validProject(index)) {
        projectNotice.textContent = 'Invalid project index. Check study.json.';
        saveDataset.disabled = true;
        return;
      }
      genealogy.hidden = !index.trials?.length;
      const trials = new Map();
      for (const trial of index.trials || []) {
        for (const key of Object.keys(trial.outputs)) trials.set(key,trial);
      }
      const groups = new Map();
      for (const [key, entry] of Object.entries(index.datasets).reverse()) {
        const trial = trials.get(key);
        const group = key.includes('/') ? key.split('/')[0] : null;
        if (group && !groups.has(group)) {
          const section = element('section','scpy-project-group');
          section.appendChild(element('strong','',index.groups?.[group] || group));
          const date = entry?.saved ? new Date(entry.saved).toLocaleString() : '';
          section.appendChild(element('div','scpy-assistant-muted', [group,date].filter(Boolean).join(' · ')));
          if (trial) section.appendChild(trialButton(study,trial,'View trial…'));
          groups.set(group, section);
          projectList.appendChild(section);
        }
        const row = element('div','scpy-project-item');
        const name = element('strong','',group ? entry.variable : key);
        name.title = key;
        const loadCopy = element('button','scpy-quiet','Load');
        loadCopy.title = 'Verify and load a copy under a new variable name.';
        loadCopy.setAttribute('aria-label', 'Load ' + key);
        loadCopy.disabled = busy;
        loadCopy.onclick = () => transfer(study, key);
        const meta = element('span','scpy-assistant-muted',
          [entry?.shape?.join?.(' × '),entry?.units].filter(Boolean).join(' · '));
        row.append(name,loadCopy,meta);
        if (!group && entry?.saved) row.appendChild(element('span','scpy-assistant-muted',new Date(entry.saved).toLocaleString()));
        if (trial && !group) row.appendChild(trialButton(study,trial,'View trial…'));
        if (entry?.focus && !trial) {
          const label = targets[entry.focus.target]?.label || entry.focus.target;
          row.appendChild(element('span','scpy-assistant-muted',`Focus at save · ${entry.focus.id} · ${label}`));
        }
        (groups.get(group) || projectList).appendChild(row);
      }
      projectList.appendChild(element('p','scpy-assistant-muted scpy-project-file',index.path));
    };
    const transfer = (study, key) => run(async () => {
      if (selected() !== study) return;
      const widget = manager.findWidget(study.notebook);
      const kernelId = widget?.sessionContext?.session?.kernel?.id;
      if (!kernelId) throw new Error('Open the study notebook and connect a kernel first.');
      const request = {workspace:workspacePath, study:study.folder, study_id:study.study_id,
        notebook:study.notebook, revision:study.project?.sha256};
      if (key) {
        Object.assign(request,{action:'restore',key});
      } else {
        const live = await inspectDatasets(widget, null, request);
        if (live.status !== 'idle' || !live.objects.length) {
          throw new Error('No live datasets found. Create an NDDataset in the study notebook first.');
        }
        const candidate = await assignmentCandidate(widget, live.assignment);
        const choice = await chooseSnapshots(live.objects, study, candidate, live.origins, live.diagnostics);
        if (!choice) return;
        await persistence.flush(study.folder);
        if (choice.trial?.cell_paths && !candidate.unchanged(choice.trial.cell_paths)) {
          throw new Error('Cell changed. Review the trial again or save without a cell.');
        }
        Object.assign(request,{action:'save', ...choice,
          context_revision:persistence.entries.get(study.folder).revision});
      }
      if (selected() !== study || manager.findWidget(study.notebook) !== widget ||
          widget.context.path !== study.notebook) throw new Error('Study notebook changed. Please retry.');
      messages.delete(study);
      const result = await projectAction(widget, kernelId, request);
      if (result.project) {
        study.project = result.project;
        study.project_token = result.project_token;
        const count = result.keys?.length || 1;
        messages.set(study, count === 1 ? `Saved and verified ${result.key}.` : `Saved and verified ${count} datasets together.`);
      } else {
        messages.set(study,`Loaded into ${result.variable}. Check the source and processing before reuse.`);
      }
    });
    saveDataset.onclick = () => transfer(selected());
    const chooseSnapshots = async (candidates, study, candidate, origins, proposals = []) => {
      const body = new Widget({node:element('div','scpy-snapshot-form')});
      const field = element('label','scpy-study-field','Group name (optional)');
      const label = document.createElement('input');
      label.maxLength = 120;
      label.placeholder = 'e.g. MCR-ALS · 3 components';
      field.appendChild(label);
      const list = element('div','scpy-snapshot-list');
      list.setAttribute('role','group');
      list.setAttribute('aria-label','Live datasets');
      list.appendChild(element('strong','','Live datasets'));
      const boxes = candidates.map(item => {
        const row = element('label','');
        const box = document.createElement('input');
        box.type = 'checkbox';
        box.checked = candidates.length === 1;
        box.setAttribute('aria-label',item.name);
        row.append(box, element('strong','',item.name),element('span','scpy-assistant-muted',
          [item.shape.join(' × '),item.units].filter(Boolean).join(' · ')));
        list.appendChild(row);
        return box;
      });
      const record = element('label','scpy-record-trial');
      const toggle = document.createElement('input');
      toggle.type = 'checkbox';
      record.append(toggle,document.createTextNode('Record a trial'));
      const form = element('section','scpy-trial-fields');
      form.hidden = true;
      toggle.onchange = () => { form.hidden = !toggle.checked; };
      const active = activeGuides.forStudy(study.folder).guides.find(block => block.target);
      const focus = active && (targets[active.target]?.label || active.steps[Number(active.target.slice(5))]?.text);
      form.appendChild(element('p','scpy-assistant-muted', focus
        ? `Focus at save · ${methodName(active)} · ${focus}` : 'No workflow step selected.'));
      const linkRow = element('label','scpy-record-trial');
      const link = document.createElement('input');
      link.type = 'checkbox';
      linkRow.append(link,document.createTextNode('Link cells to this trial'));
      const summary = element('div','scpy-cell-paths');
      const explanation = element('p','scpy-assistant-muted',
        'Possible dependencies in execution order. Check for missing steps. Saves cell IDs, execution numbers and code hashes.');
      if (candidate) form.append(linkRow,summary,explanation);
      let paths;
      const inputs = element('div','scpy-snapshot-list');
      inputs.setAttribute('role','group');
      inputs.setAttribute('aria-label','Inputs used from Project (optional)');
      inputs.appendChild(element('strong','','Inputs used from Project (optional)'));
      const available = Object.entries(study.project?.datasets || {});
      const inputRows = [];
      for (const [key,entry] of available) {
        const row = element('label','');
        const box = document.createElement('input');
        box.type = 'checkbox';
        box.value = key;
        box.setAttribute('aria-label','Input ' + key);
        row.append(box,element('strong','',key),element('span','scpy-assistant-muted',entry.shape.join(' × ')));
        const hint = element('span','scpy-assistant-muted');
        row.appendChild(hint);
        inputRows.push({box,hint,key,manual:false});
        inputs.appendChild(row);
      }
      if (available.length) form.appendChild(inputs);
      const textField = title => {
        const field = element('label','scpy-study-field', title);
        const text = document.createElement('textarea');
        text.rows = 2;
        text.maxLength = 2000;
        field.appendChild(text);
        form.appendChild(field);
        return text;
      };
      const parameters = textField('Parameters (optional)');
      const detected = element('div','scpy-snapshot-list scpy-matched');
      detected.append(element('strong','','Include matching diagnostics'),
        element('p','scpy-assistant-muted','Confirm the source. Matching data alone cannot establish provenance. Regression metrics follow target order.'));
      const rows = proposals.map(item => {
        const label = element('label','');
        const box = document.createElement('input');
        box.type = 'checkbox';
        label.append(box,element('div','',resultSummary({result_diagnostics:[item]})));
        detected.appendChild(label);
        return {item,box,label};
      });
      form.appendChild(detected);
      const diagnostics = textField('Reported diagnostics (optional)');
      diagnostics.placeholder = 'e.g. reconstruction error, stopping criterion or RMSEP';
      const observation = textField('Observation (optional)');
      form.appendChild(element('p','scpy-assistant-muted',
        'These declarations are stored in study.json. You can add them to the journal after review.'));
      body.node.append(field,list,record,form,element('p','scpy-assistant-muted',
        'One new .pscp revision keeps the selected copies together. Previous files and live variables are kept.'));
      const dialog = new Dialog({title:'Save datasets to Project',body,
        buttons:[Dialog.cancelButton(), Dialog.okButton({label:'Save copies'})]});
      const submit = dialog.node.querySelector('.jp-mod-accept');
      const validate = () => { if (submit) submit.disabled = !boxes.some(box => box.checked); };
      const suggestInputs = () => {
        const proposed = restoredInputs(paths, origins, study.project?.datasets);
        for (const row of inputRows) {
          const names = Object.keys(proposed).filter(name => Object.hasOwn(proposed[name],row.key));
          const parent = study.project?.trials?.find(item => Object.hasOwn(item.outputs,row.key));
          row.hint.textContent = names.length
            ? 'Restored for ' + names.join(', ') + (parent ? ' · ' + parent.label : '') : '';
          row.hint.hidden = !names.length;
          if (!row.manual) row.box.checked = link.checked && names.length > 0;
        }
      };
      for (const row of inputRows) row.box.onchange = () => { row.manual = true; };
      link.onchange = suggestInputs;
      const updateSelection = () => {
        validate();
        link.checked = false;
        const names = candidates.filter((_,i) => boxes[i].checked).map(item => item.name);
        for (const row of rows) {
          row.label.hidden = !names.includes(row.item.variable);
          if (row.label.hidden) row.box.checked = false;
        }
        detected.hidden = !rows.some(row => !row.label.hidden);
        paths = candidate?.select(names);
        linkRow.hidden = summary.hidden = explanation.hidden = !paths;
        summary.textContent = paths ? pathSummary(paths) : '';
        suggestInputs();
      };
      list.onchange = updateSelection;
      updateSelection();
      const result = await dialog.launch();
      if (!result.button.accept) return null;
      const variables = candidates.filter((_,i) => boxes[i].checked)
        .map(({name, identity}) => ({variable:name, identity}));
      if (!variables.length) return null;
      const choice = {variables,label:label.value.trim()};
      const selectedInputs = inputRows.filter(row => row.box.checked).map(row => row.key);
      const tokens = selectedDiagnostics(rows);
      if (toggle.checked) choice.trial = {
        ...(tokens.length ? {diagnostic_tokens:tokens} : {}),
        inputs:selectedInputs,
        ...(link.checked && paths ? {cell_paths:paths,
          restored_inputs:restoredInputs(paths, origins, study.project?.datasets, selectedInputs)} : {}),
        parameters:parameters.value, diagnostics:diagnostics.value, observation:observation.value
      };
      return choice;
    };
    const chooseDataset = async candidates => {
      const picker = document.createElement('select');
      picker.setAttribute('aria-label', 'Dataset to use');
      for (const object of candidates) {
        const option = element('option', '', `${object.name} · ${object.shape.join(' × ')} · ${object.axis_units}`);
        option.value = object.name; picker.appendChild(option);
      }
      const body = new Widget({node:element('div','scpy-study-field')});
      body.node.appendChild(picker);
      const result = await showDialog({title:'Choose the dataset to use', body,
        buttons:[Dialog.cancelButton(), Dialog.okButton({label:'Use dataset'})]});
      if (!result.button.accept) throw new Error('Dataset selection cancelled.');
      return candidates.find(object => object.name === picker.value);
    };
    inspectButton.addEventListener('click',()=>run(async()=>{
      const study = selected();
      if (!study) return;
      const source = sourcePath(selectedFile());
      const widget = manager.findWidget(study.notebook);
      const kernel = await inspectDatasets(widget, source);
      if (kernel.status !== 'idle' || !kernel.objects.length) throw new Error('No live datasets available. Connect an idle notebook kernel first.');
      const choice = await chooseDataset(kernel.objects);
      const current = await inspectDatasets(widget, source);
      if (selected()?.folder !== study.folder || sourcePath(selectedFile()) !== source) {
        throw new Error('Study or source changed during dataset selection. Choose the dataset again.');
      }
      if (current.id !== kernel.id || !current.objects.some(object => object.name === choice.name && object.identity === choice.identity)) {
        throw new Error('The dataset or kernel changed during selection. Choose the dataset again.');
      }
      const state = activeGuides.forStudy(study.folder);
      state.datasetVariable = choice.name;
      state.datasetChoice = {source, kernel:kernel.id, name:choice.name, identity:choice.identity};
      renderActiveContext();
    }));
    activateGuide.addEventListener('click', () => {
      const study = selected();
      if (!study || study.folder !== dialogStudy || busy || editing || !dialog) return;
      const guide = currentGuide() || {id:'custom', title:'Custom method', steps:[custom.value.trim()]};
      const block = activeGuides.append(study.folder, guide);
      expanded.add(block);
      dialog.resolve(0);
    });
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
        if (pending) status.textContent = `Selected study: ${item.title}.`;
        render();
      },
      openNotebook: async (item, current) => {
        const widget = manager.openOrReveal(item.notebook, undefined, undefined, {activate:false});
        if (!widget) throw new Error('The study notebook could not be opened.');
        await widget.revealed;
        if (!current()) return;
        activeDocumentPath = item.notebook;
        lastStudyMain = widget;
        app.shell.activateById(widget.id);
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
      rollback: async (previous, current) => {
        if (!current()) return;
        if (lastStudyMain && !lastStudyMain.isDisposed && studyFor(lastStudyMain)?.folder === previous.folder) app.shell.activateById(lastStudyMain.id);
        else await navigation.openNotebook(previous, current);
        status.textContent = 'Study change cancelled. Your tabs are still open.';
      },
      failed: error => {
        status.textContent = error.message; status.dataset.error = 'true';
      }
    });
    copyContext.addEventListener('click', () => run(async () => {
      const item = selected(); if (!item) return;
      await persistence.flush(item.folder);
      const saved = await request('GET', undefined, contextEndpoint + '?study=' + encodeURIComponent(item.folder));
      const context = JSON.stringify({study: item.folder, notebook: item.notebook, notes: item.notes,
        language: item.language, guides: saved.guides, selected_source: saved.selected_dataset,
        nmr_target: saved.nmr_target}, null, 2);
      try {
        if (!navigator.clipboard?.writeText) throw new Error('Clipboard unavailable');
        await navigator.clipboard.writeText(context);
        status.textContent = 'Study context copied.';
      } catch (_) {
        const body = new Widget({node:element('div')});
        const text = document.createElement('textarea'); text.value = context; text.readOnly = true;
        text.style.cssText = 'width:600px;max-width:70vw;height:260px;'; body.node.appendChild(text);
        await showDialog({title:'Copy study context', body, buttons:[Dialog.okButton({label:'Close'})], focusNodeSelector:'textarea'});
      }
    }));
    const createStudy = (demo = false) => run(async () => {
      const directoryEndpoint = settings.baseUrl.replace(/\/$/, '') + '/scpy-assistant/directories';
      const result = await showDialog({title: demo ? 'Create FTIR example study' : 'New SpectroChemPy study',
        body: new StudyForm(platform, path => request('POST', {path}, directoryEndpoint), async () => (await request()).default_data_dir, demo),
        buttons: [Dialog.cancelButton(), Dialog.okButton({label: 'Create study'})], focusNodeSelector: 'input[name="title"]'});
      if (!result.button.accept) {status.textContent = summary; return;}
      status.textContent = 'Creating your study...';
      const item = await request('POST', result.value);
      await load(item.folder);
      await navigation.go(item, {notebook:true});
    });
    create.addEventListener('click', () => createStudy());
    const guideDetails = async (id = currentGuide().id) => {
      const study = selected();
      return request('GET', undefined, guideEndpoint + '/' + id + (study ? '?study=' + encodeURIComponent(study.folder) : ''));
    };
    viewGuide.addEventListener('click', () => openReference(currentGuide().id));
    const openReference = guideId => run(async () => {
      const guide = await guideDetails(guideId);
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
    });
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
        status.textContent = guide.study_copy ? 'Request copied. It points to your adapted study guide.' : 'Request copied with the guide context. Paste it into your agent.';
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
      else {
        if (item) lastStudyMain = change.newValue;
        if (!busy && !dialog) renderActiveContext();
      }
    });
    restorer.add(panel, 'scpy-assistant:panel');
    app.shell.add(panel, 'left', {rank: 600});
    const command = 'scpy-assistant:show';
    app.commands.addCommand(command, {label: 'SpectroChemPy Assistant', execute: () => {app.shell.activateById(panel.id); return run(async () => {await load(); if (selected()) await navigation.go(selected());});}});
    palette.addItem({command, category: 'SpectroChemPy'});
    for (const [id,label,button] of [['new-study','New SpectroChemPy study',create],['refresh','Refresh SpectroChemPy studies',refresh],['open-notebook','Open study notebook',open],['copy-context','Copy study context',copyContext]]) {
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
    if (desktop) {
      const externalAgents = 'scpy-assistant:external-agents';
      app.commands.addCommand(externalAgents, {
        label: 'External agents settings',
        execute: () => {window.location.assign(settings.baseUrl.replace(/\/$/, '') + '/scpy-assistant/desktop/external-agents');},
      });
      palette.addItem({command: externalAgents, category: 'SpectroChemPy'});
    }
    addAssistantResources(app, menu, homeCommand, () => nmr, rendermime);
    const applyDesktopSidebar = installSidebarMode(app, sections, menu, palette);
    const initialization = app.restored.then(async () => {
      applyDesktopSidebar();
      await run(() => load());
      const restoredStudy = selected();
      restoring = false;
      if (restoredStudy) await navigation.go(restoredStudy);
    });
    app.commands.addCommand('scpy-assistant:study-selection', {
      label: 'Read Assistant study selection',
      execute: () => {
        if (busy || restoring || closingTabs) return {status: 'busy'};
        const widget = app.shell.currentWidget;
        const path = widget && manager.contextForWidget(widget)?.path;
        return studySelection(selected(), widget, path, window.scpyDesktopNotebookStudies?.get(widget));
      }
    });
    app.commands.addCommand('scpy-assistant:ready', {label: 'Wait for Assistant study restoration', execute: () => initialization});
    render();
  }
};
