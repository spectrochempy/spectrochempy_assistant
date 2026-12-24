import {inspectPlotLimits} from './fft-help.js';
import {inspectApi} from './api-help.js';
import {studyInspector} from './study-inspector.js';
import {stepLocations,stepFacts,resultLines,stepLetter,diagnostics} from './step-context.js';
import {observeRuns} from './native-runs.js';
import {protectedLayout,layoutContent,excludeCells,layoutLinks,prepareLayout,pythonNotebook,checkPython,organizationPreview,organizedCells,notebookPreview,applyOrganizations} from './organize-cell.js';
import {captureCells,comparisonView,suggestedRun,sourceNotebook} from './run-comparison.js';
import {observeRestore,openingApproval,pythonSessionState,freshSessionGuard} from './restore-session.js';
import {modelSummary,executeCells,preflight,prepareRun,runRange,needsScpCheck} from './notebook-run.js';
import {pcaBranch,captureBranch,captureCompletedBranches,currentFits,pcaHistoryFits,fitIdentity,workflowStepLabel} from './pca-branch.js';
import {cellOrder,applyCellOrder,sharedOrder,splitForPlots} from './cell-order.js';
import {registerVariantToolbar} from './variant-toolbar.js';
import {changedSpan,VariantReferences,variantTarget,previousSources} from './code-variants.js';
import {resultSummary, selectedDiagnostics} from './result-diagnostics.js';
import {cellLabels, linkCell, locateCell, observeCells, scanNotebook, currentSuggestion, unlinkCell} from './workflow-cells';
import { studySelection } from './study-selection';
import { ILayoutRestorer } from '@jupyterlab/application';
import { Notification, Dialog, ICommandPalette, IMovableSectionRegistry, MainAreaWidget, showDialog } from '@jupyterlab/apputils';
import {automaticPaths,workflowPreview,analyzedPaths,notebookWorkflows,executionEvidence,stepExecution,workflowLinks,alreadyLinked,plotUpdate} from './notebook-workflow.js';
import {planWorkflow,insertWorkflow,snapshot} from './workflow-preview.js';
import {reviewWorkflow} from './preview-dialog.js';
import { readHint, readHints } from './read-hints.js';
import { hasCellTemplates, importLabels, insertWorkflowCell } from './import-cells.js';
import { chooseData } from './data-picker.js';
import { FileDialog, IFileBrowserFactory } from '@jupyterlab/filebrowser';
import { IMainMenu } from '@jupyterlab/mainmenu';
import { graphView } from './trial-graph';
import { appendTrialNote, pathSummary, restoredSummary, trialNote } from './trial-notes';
import { assignmentCandidate, projectAction, restoredInputs, validProject } from './study-project';
import {workflowReview, workflowReviewer} from './workflow-proposal';
import { ActiveGuides, linkedSteps, editSteps, workflowChoices, inspectDatasets, StudyContextPersistence } from './active-context';
import { IDocumentManager } from '@jupyterlab/docmanager';
import { IRenderMimeRegistry, MimeModel } from '@jupyterlab/rendermime';
import { ServerConnection } from '@jupyterlab/services';
import { LabIcon } from '@jupyterlab/ui-components';
import { Widget } from '@lumino/widgets';
import logo from '../src/scpy_installer/assets/scpy.png';
import './assistant-panel.css';
import {nmrMethods,nmrDefaults,nmrCode} from './nmr-methods.js';
import {openPhase} from './phase-preview.js';
import { addAssistantResources, element } from './assistant-home';
import { installSidebarMode } from './assistant-sidebar';
import { StudyNavigation, studyFromStartup, discoverNotebookStudy } from './study-navigation';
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
  constructor(platform, browseDirectories, readDefault, demo, readGallery) {
    super({node: element('div', 'scpy-study-form')});
    const field = (label, input) => {
      const container = element('label', 'scpy-study-field', label);
      container.appendChild(input);
      this.node.appendChild(container);
    };
    if (!demo) {
      this.source = element('select','');
      this.source.append(new Option('Blank notebook','blank'), new Option('Gallery example','gallery'));
      field('Start from',this.source);
    }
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
    const local = element('fieldset','scpy-local-data');
    this.node.appendChild(local);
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
    while (local.nextSibling) local.append(local.nextSibling);
    this.setupGallery(local,readGallery);
  }
  setupGallery(local,readGallery) {
    const picker=element('div','scpy-data-picker scpy-gallery-picker');
    const search=element('input','');
    search.type='search';
    search.placeholder='Method, dataset or plugin';
    search.setAttribute('aria-label','Search gallery');
    const list=element('select','');
    list.size=6;
    list.setAttribute('aria-label','Gallery examples');
    const detail=element('p','');
    detail.setAttribute('role','status');
    const retry=element('button','','Retry');
    retry.type='button';
    retry.hidden=picker.hidden=true;
    picker.append(search,list,detail,retry,element('p','',
      'A copy opens with cleared outputs and its own data folder. Review the code and plugin requirements before running.'));
    this.node.append(picker);
    let catalogue, loading=false, blankTitle='', suggested='';
    const update=()=>{
      if (this.source.value!=='gallery') return;
      const item=catalogue?.examples.find(e=>e.id===list.value);
      if (!this.studyTitle.value || this.studyTitle.value===suggested) {
        this.studyTitle.value=suggested=item?.title || '';
      }
      this.gallery=item ? {id:item.id,revision:catalogue.revision} : null;
      if (catalogue) {
        const details=item?[item.summary,item.tags]:['No matching examples.'];
        detail.textContent=[catalogue.notice,...details].filter(Boolean).join('\n');
      }
      this.studyTitle.setCustomValidity(item ? '' : 'Select a gallery example first.');
      this.studyTitle.dispatchEvent(new Event('input',{bubbles:true}));
    };
    list.onchange=update;
    search.oninput=()=>{
      if (!catalogue) return;
      const terms=search.value.toLowerCase().trim().split(/\s+/);
      list.replaceChildren();
      for (const item of catalogue.examples) {
        const text=[item.title,item.tags,item.summary].join(' ').toLowerCase();
        if (terms.every(term=>text.includes(term))) list.append(new Option(item.title,item.id));
      }
      list.selectedIndex=0;
      update();
    };
    const load=async()=>{
      if (loading || catalogue) return;
      loading=true;
      retry.hidden=true;
      detail.textContent='Loading gallery…';
      try {
        catalogue=await readGallery();
        if (!this.isDisposed) search.oninput();
      } catch {
        detail.textContent='Gallery unavailable. Retry or choose Blank notebook.';
        retry.hidden=false;
      } finally { loading=false; }
    };
    retry.onclick=load;
    this.source.onchange=()=>{
      const gallery=this.source.value==='gallery';
      local.disabled=local.hidden=gallery;
      picker.hidden=!gallery;
      if (gallery) {
        blankTitle=this.studyTitle.value;
        update();
        void load();
      } else {
        this.gallery=null;
        this.studyTitle.value=blankTitle;
        this.studyTitle.setCustomValidity('');
        this.studyTitle.dispatchEvent(new Event('input',{bubbles:true}));
      }
    };
  }
  getValue() {
    if (this.source?.value==='gallery') return {title:this.studyTitle.value.trim(),language:this.language.value,gallery:this.gallery};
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
    const create = element('button', 'scpy-quiet', '+ New study…');
    const refresh = element('button', 'scpy-quiet', 'Refresh list');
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
    const open = element('button', 'scpy-quiet', 'Open notebook');
    const notes = element('button', '', 'Open study notes');
    const data = element('button', 'scpy-quiet', 'Browse data…');
    const copyContext = element('button', 'scpy-quiet', 'Copy context for an agent');
    notes.classList.add('scpy-quiet');
    notes.textContent = 'Study notes';
    const shortcuts = element('div','scpy-study-shortcuts');
    const dataSummary = element('p', 'scpy-data-summary');
    const dataMetadata = element('p', 'scpy-data-metadata');
    const resetWorkflow=element('button','scpy-quiet','Reset workflow…');
    const trashStudy=element('button','scpy-quiet scpy-delete-study','Delete study…');
    const management = element('div','scpy-study-shortcuts scpy-study-management');
    management.append(create,refresh,trashStudy);
    const showInspector=element('button','scpy-quiet','Help & results');
    showInspector.title='Open study help, results, journal and history in the right sidebar.';
    shortcuts.append(open,notes,data,showInspector);
    card.append(management,shortcuts);
    for (const [button, hint] of [
      [create, 'Start with a blank notebook or a gallery example in a new study.'],
      [trashStudy, 'Move this study and local files to Trash after confirmation. External data stay in place.'],
      [resetWorkflow, 'Clear methods, links and progress. Keep notebook cells, files and recorded trials.'],
      [refresh, 'Refresh the study list without changing notebooks or data.'],
      [open, 'Open or reveal this study’s notebook without running any cells.'],
      [notes, 'Open this study’s notes, decisions and construction history.'],
      [data, 'Browse study data or the default SpectroChemPy folder without loading data. Select a file or folder to include it in the study context.'],
      [copyContext, 'Copy paths, workflow steps and selected source as JSON to paste into an agent. Nothing is sent.']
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
    const projectActions=element('div','scpy-method-actions scpy-workflow-actions');
    projectActions.append(saveDataset,genealogy);
    projectCard.append(projectActions, projectNotice, projectList);
    genealogy.onclick = () => openHistory();
    const openHistory = async initialTrial => {
      const study = selected();
      const index = study?.project;
      if (busy || !validProject(index) || !index?.trials?.length) return;
      let requested, journal;
      const body = new Widget({node:graphView(index,key => {
        requested = key;
        historyDialog.reject();
      },{
        initialTrial,language:study.language,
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
    const tools = element('div','scpy-method-actions scpy-workflow-actions');
    const organizeAll=element('button','scpy-quiet scpy-organize-notebook','Organize notebook…');
    organizeAll.title='Choose code cells to split and review the proposed Markdown text. No code runs.';
    const historyButton=element('button','scpy-quiet','Notebook history…');
    historyButton.title='Restore cells and step links saved before organizing or restoring.';
    tools.append(addMethod);
    const editorTools=element('section','scpy-organize-card');
    editorTools.setAttribute('aria-label','Notebook editing');
    editorTools.append(cellContext,organizeAll);
    const moreTools=element('details','scpy-study-more scpy-workflow-tools');
    const autoLabel=element('label','scpy-preview-heading');
    const autoDetect=element('input','');
    autoDetect.type='checkbox';
    autoLabel.append(autoDetect,' Automatically link recognized methods');
    const secondary=element('div','scpy-method-actions');
    secondary.append(analyze,historyButton);
    const previewTools = element('div','scpy-method-actions scpy-preview-tools');
    const previewNotebook = element('button','scpy-quiet','Preview notebook');
    const generateMissing = element('button','scpy-quiet','Generate missing steps');
    previewTools.append(previewNotebook,generateMissing);
    const notebookHeader=element('div','scpy-notebook-header');
    const executionTools=element('section','scpy-run-bar');
    executionTools.setAttribute('aria-label','Notebook actions');
    executionTools.hidden=true;
    const runButtons=element('div','scpy-run-buttons');
    const orderNotice=element('div','scpy-order-notice');
    const restore=element('section','scpy-restore');
    const restoreRun=element('button','scpy-assistant-primary','Run notebook…');
    const later=element('button','','Later');
    const restoreActions=element('div','scpy-method-actions');
    restoreActions.append(restoreRun,later);
    const restoreTitle=element('strong');
    const restoreHint=element('div');
    const guideFirstRun=detected=>{
      restoreTitle.textContent=detected?'Start here':'Restore notebook session';
      restoreHint.textContent=detected ?
        'Expand a method to review its steps. Run the notebook to see results.' :
        'No cells have run in this kernel. Run the notebook to recreate datasets and models.';
      restoreRun.classList.add('scpy-assistant-primary');
    };
    restore.append(restoreTitle,restoreHint,restoreActions);
    restore.hidden=true;
    const compareRuns=element('button','scpy-quiet','Compare notebook runs…');
    const automatic=element('input','');
    automatic.type='checkbox';
    const preference='scpy-assistant.nativeRuns';
    const historyEnabled=()=>{
      try {return localStorage.getItem(preference)!=='off';}
      catch {return false;}
    };
    const syncHistory=()=>{automatic.checked=historyEnabled();};
    syncHistory();
    const onStorage=event=>{if (!event.key || event.key===preference) syncHistory();};
    window.addEventListener('storage',onStorage);
    panel.disposed.connect(()=>window.removeEventListener('storage',onStorage));
    automatic.onchange=()=>{
      try {localStorage.setItem(preference,automatic.checked?'on':'off');}
      catch {
        automatic.checked=false;
        Notification.warning('Could not save your preference. Native run history is off in this tab.');
      }
    };
    const historyNote=element('div','scpy-assistant-muted');
    const historyLabel=element('label','');
    historyLabel.append(automatic,' Include JupyterLab and MCP runs');
    historyNote.append(historyLabel,element('div','',
      'History keeps all cell sources, even unexecuted ones, and displays from this run. Agents with study access can read them. Up to 30 runs or 16 MB.'));
    executionTools.append(orderNotice,restore,runButtons,compareRuns,historyNote);
    moreTools.append(element('summary','','Workflow tools'),autoLabel,secondary,previewTools,resetWorkflow);
    targetCard.append(blocks,suggestions,hint,tools,executionTools,editorTools,moreTools);
    addMethod.title = 'Build steps from notebook code, insert a processing cell or add a manual step.';
    previewNotebook.title = 'Review notebook cells and proposed additions without running them.';
    generateMissing.title = 'Review proposed cells for missing steps before inserting them.';
    notebookHeader.append(views);
    guideSection.append(notebookHeader, targetCard, projectCard);
    // Pin the run bar only when there is room left to read and focus a step.
    const headerSize=new ResizeObserver(()=>{
      const height=executionTools.offsetHeight;
      const pin=height>0 && height+notebookHeader.offsetHeight+220<panel.node.clientHeight;
      executionTools.classList.toggle('scpy-run-pinned',pin);
      panel.node.style.scrollPaddingBottom=(pin?height+10:0)+'px';
      panel.node.style.scrollPaddingTop=(notebookHeader.offsetHeight+6)+'px';
    });
    headerSize.observe(notebookHeader);
    headerSize.observe(executionTools);
    headerSize.observe(panel.node);
    panel.disposed.connect(()=>headerSize.disconnect());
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
    panel.node.append(contextSaveStatus);
    const activeList = element('div', 'scpy-active-guides');
    const inspectButton = element('button', 'scpy-context-change', 'Change…');
    inspectButton.title = 'Choose a dataset already loaded in this notebook’s kernel.';
    inspectButton.setAttribute('aria-label', 'Change loaded dataset');
    const datasetRow = element('div', 'scpy-context-dataset');
    datasetRow.append(contextDataset, inspectButton);
    const datasetOptions = element('details','scpy-study-more');
    datasetOptions.append(element('summary','','Active context'), dataSummary, dataMetadata, datasetRow, copyContext);
    shortcuts.after(datasetOptions);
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
    let scanAfterClose = false;
    let expanded = new WeakSet();
    let lastNotebook;
    const methodName = guide => ({
      'general-pca':'PCA', 'general-pls':'PLS', 'general-mcr':'MCR-ALS',
      'nmr-open':'NMR · Open and inspect', 'nmr-fid1d':'1D NMR · Process FID', 'nmr-2d':'2D NMR',
      'custom':guide.title || 'Custom method'
    })[guide.id] || guide.title;

    const showMethod = async (block = null) => {
      if (dialog || busy) return;
      dialogStudy = selected()?.folder;
      editing = block ? activeGuides.editMethod(dialogStudy, block) : null;
      const notebook = !block && selected() && activeNotebook(selected());
      guides.value = block?.id || (notebook ? 'notebook' : 'general-import');
      if (!guides.value) guides.value = 'custom';
      guideLabel.hidden = !!block;
      custom.value = '';
      render();
      const body = new Widget({node:element('div', 'scpy-guide-dialog')});
      body.node.appendChild(guideChooser);
      dialog = new Dialog({title:block ? methodName(block) : 'Add method', body,
        buttons:block ? [Dialog.cancelButton(),Dialog.okButton({label:'Apply changes'})]
          : [Dialog.okButton({label:'Close'})]});
      try {
        const result = await dialog.launch();
        if (editing && result.button.accept && selected()?.folder === dialogStudy) {
          const links=Object.values(block.cell_links || {}).flat();
          const removed=editing.remove ? links : links.filter(id=>!Object.values(editing.guide.cell_links || {}).flat().includes(id));
          if (!editing.apply()) {
            status.dataset.error = 'true';
            status.textContent = 'The workflow changed. Reopen the method and review your changes.';
          } else {
            if (expanded.has(block)) expanded.add(editing.guide);
            if (removed.length) {
              excludeCells(activeGuides.forStudy(dialogStudy),removed);
              activeGuides.changed(dialogStudy);
            }
          }
        }
      }
      finally {
        guideChooser.remove();
        dialog = editing = dialogStudy = null;
        const scan = scanAfterClose;
        scanAfterClose = false;
        render();
        if (scan && selected() && activeNotebook(selected()) === notebook) analyze.click();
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
    const restoreRunCopy=study=>async version=>{
      if (selected()!==study) throw Error('Study changed. Reopen the run.');
      const content=sourceNotebook(version);
      const files=app.serviceManager.contents;
      const copy=await files.newUntitled({path:study.folder,type:'notebook'});
      await files.save(copy.path,{type:'notebook',format:'json',content});
      const name=study.notebook.replace(/\.ipynb$/i,'')+'-restored-'+crypto.randomUUID().slice(0,8)+'.ipynb';
      const saved=await files.rename(copy.path,name).catch(()=>copy);
      Notification.success('Notebook copy saved in '+saved.path,{autoClose:8000});
      return saved.path;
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
        if (trial.run_sha256) {
          const saved=element('details','');
          saved.append(element('summary','','Saved notebook run'));
          body.node.append(saved);
          try {
            const {version}=await workflowHistory(study,{action:'trial_run',trial_id:trial.id});
            saved.append(comparisonView(element,[version],true,restoreRunCopy(study)));
          } catch (error) {
            saved.open=true;
            saved.append(element('p','','Cannot open this run. '+error.message));
          }
        }
        const answer = await showDialog({title:trial.label, body,
          buttons:[Dialog.cancelButton({label:'Close'}),Dialog.okButton({label:'Add to study notes'})]});
        if (!answer.button.accept || selected() !== study) return;
        await addNote(study,trial);
      });
      return button;
    };
    let openingMode="ask", openingRequest=0;
    let observedNotebook, stopObserving, stopRestore, dismissRestore;
    const firstPcaRun=()=>restore.hidden ?
      'No PCA runs saved yet. Clean run… restarts the kernel and saves the first linked run. Save any variables you need first.' :
      'No PCA runs saved yet. Choose Run notebook… to save the first linked run.';
    const updateRestore=()=>{
      restore.hidden=openingMode==='manual' || !dismissRestore || !restoreRun.onclick;
      const remaining=runButtons.firstElementChild;
      if (remaining) remaining.hidden=!restore.hidden;
      for (const hint of blocks.querySelectorAll('.scpy-empty-history')) hint.textContent=firstPcaRun();
    };
    const activeNotebook = study => {
      const widget = app.shell.currentWidget;
      const path = widget && manager.contextForWidget(widget)?.path;
      const info = studySelection(study,widget,path,window.scpyDesktopNotebookStudies?.get(widget));
      return info.status === 'selected' && info.active_notebook === study?.notebook ? widget.content : null;
    };
    // A deliberate click can change the trial target. Automatic cell advances,
    // typing and programmatic navigation must leave a manual choice alone.
    function followCell(event) {
      if (event.button!==0 || event.shiftKey || event.ctrlKey || event.metaKey || event.altKey ||
          busy || dialog || editing || closingTabs || restoring || !blocks.getClientRects().length) return;
      const study=selected();
      const notebook=observedNotebook;
      if (!study || !notebook || activeNotebook(study)!==notebook ||
          !persistence.entries.get(study.folder)?.loaded) return;
      const cell=notebook.activeCell;
      const id=cell?.model.id;
      if (!cell?.node.contains(event.target) || locateCell(notebook,id)<0) return;
      const state=activeGuides.forStudy(study.folder);
      const matches=linkedSteps(state.guides,guideInventory,targets,id);
      if (!matches.length) {
        activeGuides.clearTarget(study.folder);
        renderActiveContext();
        return;
      }
      if (matches.length!==1) return;
      const [{block,key}]=matches;
      if (block.target!==key || !expanded.has(block)) {
        expanded.add(block);
        activeGuides.focus(study.folder,block,key);
        renderActiveContext();
      }
      blocks.querySelector('button[aria-pressed="true"]')?.scrollIntoView({block:'nearest'});
    }
    let stopRuns;
    const managedRuns=new WeakSet();
    const observeNotebook = notebook => {
      if (observedNotebook === notebook) return;
      observedNotebook?.node.removeEventListener('click',followCell,true);
      stopObserving?.();
      stopRestore?.();
      stopRuns?.();
      const study=selected();
      stopRuns=notebook && observeRuns(app.shell.currentWidget,
        ()=>automatic.checked && historyEnabled() && !managedRuns.has(notebook) && activeNotebook(study)===notebook,
        (cells,layout)=>saveRun(study,cells,layout),
        error=>Notification.warning('Run history could not be saved. '+error.message));
      if (notebook && notebook!==lastNotebook?.deref()) {
        expanded=new WeakSet();
        lastNotebook=new WeakRef(notebook);
        moreTools.open=false;
      }
      observedNotebook = notebook;
      notebook?.node.addEventListener('click',followCell,true);
      stopRestore=notebook && observeRestore(app.shell.currentWidget.sessionContext,dismiss=>{
        dismissRestore=dismiss;
        updateRestore();
      });
      stopObserving = notebook && observeCells(notebook, () => {
        if (!dialog && !busy && !closingTabs && !restoring) renderActiveContext();
      });
    };
    panel.disposed.connect(() => observeNotebook(null));
    const revealCell = async (study,id,range=null) => {
      if (selected() !== study) return;
      if (!activeNotebook(study)) await navigation.go(study,{notebook:true});
      const notebook = selected() === study && activeNotebook(study);
      const index = locateCell(notebook,id);
      if (index < 0) throw new Error('Cannot locate a unique linked cell in the study notebook.');
      notebook.activeCellIndex = index;
      await notebook.scrollToItem(index,'center');
      if (!range) return;
      const cell=notebook.widgets[index];
      await cell?.ready;
      if (activeNotebook(study)!==notebook || notebook.activeCell!==cell ||
          cell.model.id!==id || cell.model.sharedModel.getSource()!==range.source)
        throw Error('The cell changed. Review it again.');
      const editor=cell.editor;
      if (!editor) return;
      const start={line:range.start-1,column:0};
      const end={line:range.end-1,column:editor.getLine(range.end-1).length};
      editor.setSelection({start,end});
      editor.revealPosition(start);
    };
    const showCell = (study,id,range=null) => run(()=>revealCell(study,id,range));
    const layoutRequest=(study,values)=>request('POST',{
      study:study.folder,study_id:study.study_id,notebook:study.notebook,...values
    },settings.baseUrl.replace(/\/$/,'')+'/scpy-assistant/variants');
    const guardLayout=(study,widget,notebook,model,before,state)=>{
      const links=JSON.stringify(layoutLinks(state.guides));
      return ()=>{
        if (!persistence.canOrganize(study.folder))
          throw Error('Load the saved study context before changing the notebook layout.');
        if (selected()!==study || widget.isDisposed || app.shell.currentWidget!==widget ||
            activeNotebook(study)!==notebook || widget.context.model!==model ||
            activeGuides.forStudy(study.folder)!==state || links!==JSON.stringify(layoutLinks(state.guides)) ||
            before!==JSON.stringify(layoutContent(model)) ||
            widget.context.sessionContext?.session?.kernel?.status==='busy')
          throw Error('Notebook or workflow changed or running. Wait and review it again.');
      };
    };
    const saveLayout=async(study,state,before,reason,check)=>{
      check();
      const backup={content:JSON.parse(before),links:layoutLinks(state.guides)};
      prepareLayout(structuredClone(backup),state.guides);
      const saved=await layoutRequest(study,{action:'save_layout',reason,...backup});
      if (!saved?.path) throw Error('Backup failed. Notebook unchanged.');
      await persistence.verifyLayoutContext(study.folder);
      check();
    };
    const restoreLayout=(study,notebook)=>run(async()=>{
      const widget=app.shell.currentWidget,model=notebook.model;
      const state=activeGuides.forStudy(study.folder);
      const before=JSON.stringify(layoutContent(model));
      const check=guardLayout(study,widget,notebook,model,before,state);
      check();
      const {versions}=await layoutRequest(study,{action:'layouts'});
      if (!versions.length) {
        await showDialog({title:'Notebook history',body:'Apply a split to save your first version here.',
          buttons:[Dialog.okButton({label:'Close'})]});
        return;
      }
      const node=element('div','scpy-notebook-preview');
      const picker=element('select','');
      picker.setAttribute('aria-label','Saved version');
      for (const name of versions) {
        const [,reason,date,time]=name.split('-');
        const stamp=date.replace(/(....)(..)(..)/,'$1-$2-$3')+'T'+time.replace(/(..)(..)(..)/,'$1:$2:$3Z');
        const option=element('option','','Before '+reason+' · '+new Date(stamp).toLocaleString());
        option.value=name;
        picker.append(option);
      }
      node.append(picker,element('p','','Replace all cells, outputs and step links with this version. Current cells and links will be saved in history/ first. Automatic linking pauses. The kernel stays unchanged. Rerun to check results.'));
      const answer=await showDialog({title:'Notebook history',body:new Widget({node}),defaultButton:0,
        buttons:[Dialog.cancelButton(),Dialog.okButton({label:'Restore previous version'})]});
      if (!answer.button.accept) return;
      const version=await layoutRequest(study,{action:'load_layout',name:picker.value});
      check();
      const {cells,links}=prepareLayout(version,state.guides);
      const writable=()=>{
        check();
        if (model.readOnly || widget.context.contentsModel?.writable===false ||
            protectedLayout(model.toJSON()))
          throw Error('Cannot replace protected cells.');
      };
      await saveLayout(study,state,before,'restore',writable);
      const shared=model.sharedModel;
      shared.transact(()=>{
        shared.deleteCellRange(0,model.cells.length);
        shared.insertCells(0,cells);
      });
      state.guides.forEach((g,i)=>{g.cell_links=links[i].links;});
      state.manualWorkflow=true;
      activeGuides.changed(study.folder);
      await persistence.flush(study.folder);
      notebook.activeCellIndex=0;
      status.textContent='Previous cells and links restored. Use Clean run to refresh the kernel.';
    });
    const organizeCell = (study,notebook,cell) => run(async()=>{
      const widget=app.shell.currentWidget;
      const model=notebook.model;
      const index=cell?locateCell(notebook,cell.id):-1;
      if (activeNotebook(study)!==notebook || (cell && (index<0 || model.cells.get(index)!==cell)))
        throw Error('Select the cell again.');
      await checkPython(widget);
      const state=activeGuides.forStudy(study.folder);
      const before=JSON.stringify(layoutContent(model));
      const check=guardLayout(study,widget,notebook,model,before,state);
      check();
      const labels=cellLabels(model.cells);
      const endpoint=settings.baseUrl.replace(/\/$/,'')+'/scpy-assistant/analysis';
      const entries=[];
      const protectedCell=c=>c.getMetadata('editable')===false || c.getMetadata('deletable')===false;
      for (let i=0;i<model.cells.length;i++) {
        const item=model.cells.get(i);
        if (item.type!=='code' || (cell && i!==index)) continue;
        const source=item.sharedModel.getSource();
        if (!cell && !source.trim().includes('\n')) continue;
        const original={...item.sharedModel.toJSON(),id:item.id,source};
        entries.push({index:i,original,source,label:labels[i],
          reason:!cell && protectedCell(item)?'Protected cell':null});
      }
      let preview;
      if (cell) {
        const {source,original}=entries[0];
        const plan=await request('POST',{organize:source},endpoint);
        if (!plan.sections) {
          const line=plan.line;
          const buttons=[Dialog.cancelButton({label:'Close'})];
          const node=element('div','scpy-notebook-preview');
          if (line) {
            node.append(element('strong','',cellLabels(model.cells)[index]+' · Line '+line),
              element('pre','scpy-organize-error',source.split('\n')[line-1]));
            buttons.push(Dialog.okButton({label:'Go to line '+line}));
          }
          node.append(element('p','',plan.reason || 'No split available.'));
          const answer=await showDialog({title:'Organize cell',body:new Widget({node}),buttons});
          if (line && answer.button.accept) await revealCell(study,cell.id,{source,start:line,end:line});
          return;
        }
        const editor=organizationPreview(element,source,plan.sections);
        preview={node:editor.node,changes:()=>[{index,cells:organizedCells(original,editor.parts())}]};
      } else {
        const candidates=entries.filter(e=>!e.reason);
        const {plans}=await request('POST',{organize_notebook:candidates.map(e=>e.source)},endpoint);
        candidates.forEach((entry,i)=>Object.assign(entry,plans[i]));
        if (!entries.some(e=>e.sections)) {
          const reasons=entries.map(e=>e.label+' · '+e.reason);
          await showDialog({title:'Organize notebook',body:['No cells available to split.',...reasons].join('\n'),
            buttons:[Dialog.okButton({label:'Close'})]});
          return;
        }
        preview=notebookPreview(element,entries);
      }
      const exportOnly=model.readOnly || widget.context.contentsModel?.writable===false || protectedLayout(JSON.parse(before));
      if (exportOnly) preview.node.prepend(element('p','','Protected notebook or cell. Only export is available because restoration replaces all cells.'));
      const answer=await showDialog({title:cell?'Organize cell · '+labels[index]:'Organize notebook',
        body:new Widget({node:preview.node}),defaultButton:0,
        buttons:[Dialog.cancelButton(),Dialog.okButton({label:'Export notebook…',actions:['export']}),
          ...(exportOnly?[]:[Dialog.okButton({label:'Apply to notebook'})])]});
      if (!answer.button.accept) return;
      await checkPython(widget);
      check();
      const changes=preview.changes();
      if (!changes.length) {
        status.textContent='No splits selected. Notebook unchanged.';
        return;
      }
      if (changes.some(({index,cells})=>{
        const item=model.cells.get(index);
        return item.executionState==='running' || locateCell(notebook,item.id)!==index ||
          cells.find(c=>c.cell_type==='code').id!==item.id;
      })) throw Error('Check cell identities and wait for execution to finish.');
      if (answer.button.actions?.includes('export')) {
        const content=structuredClone(model.toJSON());
        for (const {index,cells} of [...changes].reverse()) content.cells.splice(index,1,...cells);
        const target=await FileDialog.getExistingDirectory({manager,defaultPath:study.folder,
          title:'Export notebook · Choose a folder',label:'Only the notebook is exported. Relative data paths may need updating.'});
        if (!target.button.accept) return;
        check();
        if (target.value?.length!==1 || target.value[0].type!=='directory') throw Error('Choose one folder.');
        const path=target.value[0].path;
        const files=app.serviceManager.contents;
        const copy=await files.newUntitled({path,type:'notebook'});
        await files.save(copy.path,{type:'notebook',format:'json',content});
        const name=study.notebook.split('/').pop().replace(/\.ipynb$/i,'')+'-organized-'+crypto.randomUUID().slice(0,8)+'.ipynb';
        const exported=await files.rename(copy.path,(path?path+'/':'')+name).catch(()=>copy);
        status.textContent='Exported '+exported.path+'. Study unchanged.';
        Notification.success(status.textContent,{autoClose:8000});
        return;
      }
      if (model.readOnly || widget.context.contentsModel?.writable===false ||
          protectedLayout(model.toJSON()))
        throw Error('This notebook or cell is protected. Export instead.');
      await saveLayout(study,state,before,'organize',check);
      applyOrganizations(notebook,changes,state.guides,state);
      activeGuides.changed(study.folder);
      await persistence.flush(study.folder);
      status.textContent='Notebook organized. Automatic linking paused. Resume it in Workflow tools or analyze manually.';
      await notebook.scrollToItem(notebook.activeCellIndex,'center');
    });
    let showOrganizationHelp=true;
    const renderCell = (study,state,notebook,locked,labels) => {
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
      const heading = element('strong','',labels[position]);
      for (const {block,index,key,step} of linkedSteps(state.guides,guideInventory,targets,cell.id)) {
        entry(`Show step · ${index+1}. ${methodName(block)} · ${step.label}`,()=>{
          expanded.add(block);
          activeGuides.focus(study.folder,block,key);
        });
      }
      if (cellContext.childElementCount) {
        heading.textContent += ' · Linked';
        cellContext.prepend(heading);
      }
      if (cell.type==='code' && pythonNotebook(notebook.model) && cell.sharedModel.getSource().trim().includes('\n')) {
        if (!cellContext.childElementCount) cellContext.append(heading);
        const card=element('div','scpy-cell-split');
        const help=element('details','');
        help.open=showOrganizationHelp;
        help.append(element('summary','','Split this cell into smaller cells'),
          element('div','','Preview where to split the code and edit Markdown text. Export to keep the original. No code runs.'));
        help.ontoggle=()=>{if (help.isConnected) showOrganizationHelp=help.open;};
        const organize=element('button','scpy-quiet','Organize cell…');
        organize.disabled=locked;
        organize.title='Preview code splits and editable Markdown text for the active cell.';
        organize.onclick=()=>organizeCell(study,notebook,cell);
        card.append(help,organize);
        heading.after(card);
      }
    };
    // Keep the last complete display while a user edits or reruns the fit.
    // Only archive complete linked displays after an execution.
    const displayedRuns=new WeakMap();
    const branchRequest=(study,branch,values)=>request('POST',{
      study:study.folder,study_id:study.study_id,notebook:study.notebook,cell:branch.fitId,...values
    },settings.baseUrl.replace(/\/$/,'')+'/scpy-assistant/variants');
    const workflowHistory=(study,values)=>branchRequest(study,{fitId:'~'},values);
    let savingRuns=Promise.resolve();
    const saveRun=(study,cells,layout)=>{
      const result=savingRuns.then(async()=>{
        const {revision}=await workflowHistory(study,{action:'run_index'});
        await workflowHistory(study,{action:'snapshot',revision,cells,layout});
      });
      savingRuns=result.catch(()=>{});
      return result;
    };
    const runIndexes=new WeakMap();
    const runLabel=value=>value==='Run recorded'?'Executed':value==='No run recorded'?'Not run':value;
    const historyPanel=(study,notebook,branch,locked,active)=>{
      const group=element('div','scpy-pca-history');
      const past=element('button','scpy-quiet','PCA history…');
      past.disabled=locked;
      past.onclick=()=>run(async()=>{
        const {versions}=await branchRequest(study,branch,{action:'runs'});
        runIndexes.delete(notebook);
        const body=new Widget({node:versions.length ? comparisonView(element,versions) :
          element('p','','Run the PCA and its linked plots in order with Workflow or Shift+Enter to keep a local copy.')});
        await showDialog({title:versions.length>1?'Compare PCA runs':'PCA history',body,
          buttons:[Dialog.cancelButton({label:'Close'})]});
      });
      group.append(past);
      if (!runIndexes.has(notebook)) runIndexes.set(notebook,new Map());
      const index=runIndexes.get(notebook);
      if (!index.has(branch.fitId)) index.set(branch.fitId,
        branchRequest(study,branch,{action:'run_index'}).then(result=>result.entries).catch(()=>null));
      index.get(branch.fitId).then(entries=>{
        if (!group.isConnected || !entries) return;
        const n=entries.length;
        if (!n) {
          group.replaceChildren(element('div','scpy-assistant-muted scpy-empty-history',firstPcaRun()));
          return;
        }
        past.textContent=n>1?'Compare PCA runs ('+n+')…':'PCA history ('+n+')…';
        if (!active) return;
        for (const {components,saved} of entries.slice(-3).reverse()) {
          group.append(element('div','', (components?'n_components='+components:'PCA')+' · '+new Date(saved).toLocaleString()));
        }
        group.append(element('div','scpy-assistant-muted',
          'Workflow and Shift+Enter save completed PCA displays locally. Use Save to Project for datasets and notes.'));
      });
      return group;
    };
    const runNotebook=async(study,notebook,cells,indices,{clean=false,apply=null,shortcut=false,edited=null,opening=null}={})=>{
      const widget=app.shell.currentWidget;
      const kernel=widget?.sessionContext?.session?.kernel;
      const before=snapshot(notebook);
      const counts=before.map((_,i)=>notebook.model.cells.get(i).executionCount);
      if (!indices.length || (!apply && JSON.stringify(cells)!==JSON.stringify(before)))
        throw Error('Notebook changed. Review the cells again.');
      const guides=()=>activeGuides.forStudy(study.folder).guides;
      const expected=JSON.stringify(guides());
      const current=()=>selected()===study && activeNotebook(study)===notebook && app.shell.currentWidget===widget &&
        kernel && widget.sessionContext.session?.kernel===kernel &&
        JSON.stringify(guides())===expected;
      const unchanged=()=>current() && kernel.status==='idle' &&
        JSON.stringify(snapshot(notebook))===JSON.stringify(before) &&
        counts.every((count,i)=>notebook.model.cells.get(i).executionCount===count);
      if (!current()) throw Error('Open the notebook and wait for its kernel.');
      const plan=await prepareRun(kernel,cells,indices,clean);
      if (!unchanged()) throw Error('Check the notebook and wait for an idle kernel.');
      if (shortcut) {
        if (notebook.activeCellIndex!==indices[0] || notebook.widgets.some(w=>w!==notebook.activeCell && notebook.isSelected(w)))
          throw Error('Cell selection changed. Press Shift+Enter again.');
        if (!plan.warning) {
          const index=indices[0];
          const result=await runAndAdvance();
          if (result===false || !current()) return;
          const after=snapshot(notebook);
          if (cells.some((cell,i)=>cell.id!==after[i]?.id || cell.source!==after[i].source)) return;
          const scan=executionEvidence(after,notebook.model.cells);
          for (const block of guides()) {
            if (block.id!=='custom') continue;
            for (const fit of pcaHistoryFits(scan,block).values()) {
              const branch=pcaBranch(after,block,fit.ids[0]);
              if (branch?.plots.at(-1)!==index ||
                  ![branch.index,...branch.plots].every(i=>scan.evidence.get(after[i].id)==='Run recorded')) continue;
              const data=captureBranch(branch,after,notebook.model.cells);
              try {
                const {revision}=await branchRequest(study,branch,{action:'runs'});
                await branchRequest(study,branch,{action:'snapshot',revision,cells:data});
                runIndexes.delete(notebook);
              } catch (error) {
                throw Error('PCA ran, but the display could not be saved. '+error.message);
              }
              return;
            }
          }
          return;
        }
      }
      indices=plan.indices;
      const {fits:detected=[]}=await analyzeNotebook(notebook,cells);
      if (!unchanged()) throw Error('Notebook changed. Review the cells again.');
      const branches=new Map();
      const scan={paths:notebookWorkflows(cells)};
      for (const block of guides()) {
        if (block.id!=='custom') continue;
        for (const fit of pcaHistoryFits(scan,block).values()) {
          const branch=pcaBranch(cells,block,fit.ids[0]);
          if (branch && [branch.index,...branch.plots].some(i=>indices.includes(i)))
            branches.set(branch.fitId,{branch,previous:displayedRuns.get(notebook)?.get(branch.fitId)});
        }
      }
      const body=new Widget({node:element('div','scpy-notebook-preview')});
      const list=element('div','scpy-preview-list');
      const labels=cellLabels(cells);
      for (const index of indices) {
        const part=element('section','scpy-preview-existing');
        part.append(element('strong','',labels[index]),element('pre','',cells[index].source));
        list.append(part);
      }
      preflight(widget,indices);
      if (plan.warning) body.node.append(element('p','scpy-order-problem',plan.warning));
      if (orderNotice.childElementCount) body.node.append(element('strong','',
        'Workflow order differs. This runs the notebook in its current order. Cancel to change the order first.'));
      body.node.append(element('p','',(clean?'Restarting clears all kernel variables. ':'')+
        'Run these cells in order through the end. Check for file writes, network requests and other side effects.'),
        list,element('p','','A copy of the current notebook, including unsaved edits and outputs, will be kept in history/. All cell sources, including unexecuted cells, plus text, PNGs and available model summaries (get_params and result) will be saved locally for comparison and available to connected agents. Check for sensitive content.'));
      if (edited && !edited.previous)
        body.node.append(element('p','','No earlier code is available for this cell. Only the new run will be archived.'));
      if (edited?.previous) {
        body.node.append(element('p','','Both the earlier code below and the edited code will be stored in this study.'),
          element('pre','',edited.previous));
      }
      for (const {previous} of branches.values()) {
        if (!previous) continue;
        const saved=element('details','scpy-path-step');
        saved.append(element('summary','','Previous source and outputs to archive'));
        for (const cell of previous) {
          saved.append(element('pre','',cell.source));
          for (const output of cell.outputs) {
            if (output.text) saved.append(element('pre','',output.text));
            if (output.png) {
              const image=element('img','');
              image.alt='Previous plot';
              image.style.maxWidth='100%';
              image.src='data:image/png;base64,'+output.png;
              saved.append(image);
            }
          }
        }
        list.append(saved);
      }
      const approval=opening && await openingApproval(opening.generation,study,kernel,cells);
      const ready=()=>unchanged() && (!opening || opening.valid());
      if (!ready()) return;
      let remember;
      if (!approval?.approved || plan.warning || orderNotice.childElementCount) {
        if (approval && !approval.approved) {
          remember=document.createElement('input');
          remember.type='checkbox';
          const label=element('label','');
          label.append(remember,' Run this code automatically next time I open this study from Home. Imported files may change.');
          body.node.prepend(label);
        }
        const answer=await showDialog({title:clean?'Clean run':edited?'Run as new variant':'Review cells to run',body,defaultButton:0,
          buttons:[Dialog.cancelButton(),Dialog.okButton({label:clean?'Restart and run all':'Archive and run'})]});
        if (!answer.button.accept) return;
      } else {
        status.textContent='Running approved notebook…';
        body.dispose();
      }
      if (!ready()) throw Error('Notebook changed. Review the cells again.');
      const backup=await request('POST',{study:study.folder,study_id:study.study_id,notebook:study.notebook,
        action:'checkpoint',content:notebook.model.toJSON()},settings.baseUrl.replace(/\/$/,'')+'/scpy-assistant/variants');
      if (!backup?.path) throw Error('Notebook backup failed. No cells ran.');
      const archive=async(entry,data)=>{
        const result=await branchRequest(study,entry.branch,{action:'snapshot',revision:entry.revision,cells:data});
        entry.revision=result.revision;
        runIndexes.delete(notebook);
      };
      try {
        for (const entry of branches.values()) {
          entry.revision=(await branchRequest(study,entry.branch,{action:'runs'})).revision;
          if (entry.previous) await archive(entry,entry.previous);
        }
        if (!ready()) throw Error('Notebook changed. No cells ran.');
        preflight(widget,indices);
        if (edited?.previous) {
          await edited.archive();
          if (!unchanged()) throw Error('Code archived. Notebook changed, so no cells ran.');
        }
        if (apply) await apply();
        if (clean) {
          await kernel.restart();
          // Jupyter ignores kernel_info status messages. An empty, silent
          // execution waits for IOPub idle without consuming an input number.
          if (!current()) throw Error('Notebook changed during restart.');
          const ready=await kernel.requestExecute({code:'',silent:true,store_history:false,allow_stdin:false}).done;
          if (ready.content.status!=='ok') throw Error('Kernel restart failed.');
          // The future resolves before JupyterLab publishes the idle status.
          const deadline=Date.now()+15000;
          while (current() && kernel.status!=='idle' && kernel.status!=='dead' && Date.now()<deadline)
            await new Promise(resolve=>setTimeout(resolve,100));
          if (!unchanged()) throw Error('Check the notebook after kernel restart ('+kernel.status+').');
          for (const i of indices) notebook.model.cells.get(i).executionCount=null;
        }
        const summaries=new Map();
        managedRuns.add(notebook);
        try {
          await executeCells(widget,cells,indices,app.commands,current,async i=>{
            const text=await modelSummary(kernel,detected.filter(fit=>fit.index===i));
            if (text) summaries.set(cells[i].id,text);
          });
        } finally {managedRuns.delete(notebook);}
        const completed=captureCells(indices,cells,notebook.model.cells);
        for (const cell of completed) {
          if (summaries.has(cell.id)) cell.analysis=summaries.get(cell.id);
        }
        const {evidence}=executionEvidence(cells,notebook.model.cells);
        const snapshots=captureCompletedBranches(branches,cells,notebook.model.cells,evidence);
        for (const [entry,data] of snapshots) await archive(entry,data);
        try {
          await saveRun(study,completed,cells);
        } catch (error) {
          throw Error('Cells ran, but the comparison was not saved. '+error.message);
        }
      } catch (error) {
        throw Error(error.message+' Backup: '+backup.path);
      }
      if (remember?.checked) {
        try { approval.remember(); }
        catch { Notification.warning('Notebook ran. Automatic approval could not be saved.'); }
      }
      status.textContent='Ran '+indices.length+' code cells. Backup: '+backup.path;
    };
    const references=new VariantReferences();
    const tryVariant = (study,state,block,key,notebook,id,label,action='edit',baseline=null) => run(async()=>{
      const widget=app.shell.currentWidget;
      if (widget?.content!==notebook) throw Error('Open the study notebook first.');
      const target=variantTarget(widget,study,block,key,id,()=>selected()===study &&
        activeNotebook(study)===notebook && app.shell.currentWidget===widget && (!block || state.guides.includes(block)));
      const endpoint=settings.baseUrl.replace(/\/$/,'')+'/scpy-assistant/variants';
      const identity={study:study.folder,study_id:study.study_id,notebook:study.notebook,cell:id};
      const {versions,revision}=await request('POST',{...identity,action:'list'},endpoint);
      const archive=values=>request('POST',{...identity,...values,revision,action:'append'},endpoint);
      target.check();
      if (action==='run') {
        const cells=snapshot(notebook);
        const edited={previous:baseline,archive:async()=>{
          target.check();
          await archive({before:baseline,proposal:target.before});
          target.check();
        }};
        return runNotebook(study,notebook,cells,runRange(cells,target.index),{edited});
      }
      const body=new Widget({node:element('div','scpy-notebook-preview')});
      const editor=element('textarea','');
      const editLabel='Edit code for this variant';
      editor.setAttribute('aria-label',editLabel);
      editor.rows=Math.min(14,target.before.split('\n').length+2);
      editor.spellcheck=false;
      editor.value=target.before;
      const picker=element('select','');
      picker.setAttribute('aria-label','Code history');
      picker.append(new Option('Start from current code',''));
      const sources=previousSources(versions,target.before);
      const cells=snapshot(notebook);
      const branch=(block?[block]:state.guides).map(g=>pcaBranch(cells,g,id)).find(Boolean);
      if (branch) {
        const saved=await branchRequest(study,branch,{action:'runs'});
        for (const entry of saved.versions.reverse()) {
          const source=entry.cells[0].source;
          if (source!==target.before && !sources.has(source))
            sources.set(source,'PCA · '+new Date(entry.saved).toLocaleString()+' · '+source.split('\n')[0]);
        }
      }
      if (!block && action!=='edit') {
        const runs=await workflowHistory(study,{action:'runs'});
        for (const entry of runs.versions.reverse()) {
          const source=entry.cells.find(c=>c.id===id)?.source;
          if (source && source!==target.before && !sources.has(source))
            sources.set(source,'Notebook run · '+new Date(entry.saved).toLocaleString());
        }
      }
      target.check();
      const choices=[...sources];
      if (baseline && action!=='history') {
        const index=choices.findIndex(([source])=>source===baseline);
        if (index>=0) choices.splice(index,1);
        choices.unshift([baseline,'Earlier code in this session']);
      }
      if (action!=='edit') {
        const title={compare:'Compare changes',restore:'Restore previous code',history:'Variant history'}[action];
        if (!choices.length) {
          await showDialog({title,body:'No different version of this cell is available yet.',
            buttons:[Dialog.okButton({label:'Close'})]});
          return;
        }
        picker.replaceChildren(...choices.map(([,text],i)=>new Option(text,String(i))));
        const old=element('pre',''),now=element('pre','');
        picker.onchange=()=>{
          const diff=changedSpan(choices[picker.selectedIndex][0],target.before);
          [old,now].forEach((pre,i)=>{
            const [prefix,change,suffix]=diff[i];
            pre.replaceChildren(prefix,element('mark','',change),suffix);
          });
        };
        picker.onchange();
        const list=element('div','scpy-preview-list');
        list.append(element('strong','','Earlier code'),picker,old,
          element('strong','','Current code'),now);
        body.node.append(list,element('p','','Restoring archives both versions and replaces only this cell’s code. Outputs and kernel state stay unchanged.'));
        const answer=await showDialog({title:title+' · '+label,body,defaultButton:0,
          buttons:[Dialog.cancelButton(),Dialog.okButton({label:'Archive & restore'})]});
        if (answer.button.accept) await target.apply(choices[picker.selectedIndex][0],archive);
        return;
      }
      choices.forEach(([,title],i)=>picker.append(new Option(title,String(i+1))));
      const drafts=new Map();
      let previous='';
      picker.onchange=()=>{
        drafts.set(previous,editor.value);
        previous=picker.value;
        editor.value=drafts.get(previous) ?? (previous ? choices[Number(previous)-1][0] : target.before);
      };
      const content=element('div','scpy-preview-list');
      const section=element('section','scpy-preview-proposal');
      section.append(element('strong','','Current code (read-only)'),element('pre','',target.before));
      if (choices.length) section.append(picker);
      section.append(element('strong','',editLabel),editor);
      content.append(section);
      body.node.append(element('p','','Applying stores both versions in the study folder. Cancel if either version contains secrets.'),
        content,element('p','','Only this cell changes. Existing outputs belong to the previous run. Save important results in Project before rerunning.'));
      const buttons=[Dialog.cancelButton(),Dialog.okButton({label:'Archive & apply'})];
      buttons.push(Dialog.okButton({label:'Run variant…',actions:['branch']}));
      const answer=await showDialog({title:'Try a variant · '+label,body,buttons,defaultButton:1});
      if (!answer.button.accept) return;
      const apply=()=>target.apply(editor.value,archive);
      if (answer.button.actions?.includes('branch')) {
        const cells=snapshot(notebook);
        cells[target.index].source=editor.value;
        if (!editor.value.trim()) throw Error('Enter code before running a variant.');
        return runNotebook(study,notebook,cells,runRange(cells,target.index),{apply});
      }
      await apply();
      status.textContent='Variant applied. Review and run the cell yourself. Code history is available in Try a variant.';
      await notebook.scrollToItem(target.index,'center');
    });
    const refreshVariants=registerVariantToolbar(app.commands,()=>{
      const study=selected();
      const notebook=study && activeNotebook(study);
      const cell=notebook?.activeCell?.model;
      if (cell?.type!=='code' || !study.study_id || !pythonNotebook(notebook.model)) return null;
      const source=cell.sharedModel.getSource();
      const previous=references.previous(cell);
      const enabled=persistence.canOrganize(study.folder) && !busy && !dialog && !notebook.model.readOnly && cell.getMetadata('editable')!==false &&
        cell.executionState!=='running' && !!source.trim() && source.length<=50000;
      return {study,notebook,cell,source,previous,enabled,edited:!!previous || !!(cell.isDirty && cell.executionCount)};
    },(action,{study,notebook,cell,previous})=>{
      if (action==='organize') return organizeCell(study,notebook,cell);
      const label=cellLabels(notebook.model.cells)[notebook.activeCellIndex];
      return tryVariant(study,activeGuides.forStudy(study.folder),null,null,notebook,cell.id,label,action,previous);
    });
    const canLinkPath=(path,state,update)=>path.steps.length<=32 &&
      path.steps.every(step=>step.ids.length<=32) && (!!update || state.guides.length<8);
    const reviewPath = async (cells,path,update,allowed) => {
      const labels=cellLabels(cells);
      const body=new Widget({node:element('div','scpy-notebook-preview')});
      body.node.append(element('p','','Proposed from notebook order. Expand a step to check the code. No execution or results verified.'));
      const list=element('div','scpy-preview-list');
      body.node.append(list);
      for (const [i,step] of path.steps.entries()) {
        const part=element('details','scpy-path-step');
        const label=element('summary','',(update?.insertions.includes(i)?'New · ':'')+(i+1)+'. '+step.text);
        label.append(element('span','', step.indices.map(n=>labels[n]).join(', ')));
        part.append(label);
        for (const index of step.indices) {
          part.append(element('strong','',labels[index]),element('pre','',cells[index].source));
        }
        list.append(part);
      }
      body.node.append(element('p','',allowed ? update ?
        'Insert the new plot steps into the existing method. Keep all existing links and decisions.' :
        'Add an editable method with links to these cells. The notebook and project trials stay unchanged.' :
        'This method exceeds the study limits. Review the steps individually.'));
      const buttons=[Dialog.cancelButton({label:allowed?'Cancel':'Close'})];
      if (allowed) buttons.push(Dialog.okButton({label:update?'Update method':'Add to workflow'}));
      const answer=await showDialog({title:'Detected method · '+path.name,body,buttons});
      return answer.button.accept;
    };
    const linkPath=(study,path,update)=>{
      const block=update?.block || activeGuides.append(study.folder,{id:'custom',title:workflowPreview(path).title,steps:path.steps.map(step=>step.text)});
      if (update) {
        editSteps(block,steps=>{
          for (const i of update.insertions) steps.splice(i,0,{text:path.steps[i].text,enabled:true});
        });
        for (const i of update.insertions) block.cell_links['step-'+i]=path.steps[i].ids;
      } else block.cell_links=workflowLinks(path);
      for (const i of update?.insertions ?? block.steps.keys()) {
        if (fitIdentity(block.steps[i].text)) block.steps[i].generated_fit=true;
      }
      activeGuides.changed(study.folder);
      return block;
    };
    const addPath = (study,state,notebook,cells,path,reviewDetails) => run(async()=>{
      const update=plotUpdate(path,state.guides);
      const original=JSON.stringify(state.guides);
      const allowed=canLinkPath(path,state,update);
      if ((reviewDetails || update || !allowed) && !await reviewPath(cells,path,update,allowed)) return;
      if (!allowed) return;
      if (selected()!==study || activeNotebook(study)!==notebook ||
          JSON.stringify(state.guides)!==original || JSON.stringify(snapshot(notebook))!==JSON.stringify(cells) || alreadyLinked(path,state.guides)) {
        throw new Error('The notebook or workflow changed. Analyze it again.');
      }
      const block=linkPath(study,path,update);
      expanded.add(block);
      status.textContent=update?'Method updated. No cells ran.':'Method added to workflow. No cells ran.';
      requestAnimationFrame(()=>{
        if (selected()!==study || activeNotebook(study)!==notebook || !blocks.offsetHeight) return;
        const method=blocks.children[state.guides.indexOf(block)];
        if (!method) return;
        const header=notebookHeader.getBoundingClientRect();
        const top=Math.max(panel.node.getBoundingClientRect().top,header.bottom);
        panel.node.scrollTop+=method.getBoundingClientRect().top-top-8;
        method.querySelector('summary').focus({preventScroll:true});
        if (!matchMedia('(prefers-reduced-motion: reduce)').matches)
          method.animate([{backgroundColor:'var(--jp-brand-color3)'},{backgroundColor:'transparent'}],1400);
      });
    });
    let scanGeneration = 0;
    const review = new WeakMap();
    const analyses=new WeakMap();
    const codeSources=cells=>cells.map(cell=>cell.type==='code'?cell.source:'');
    const analyzeNotebook=(notebook,cells,retry=false)=>{
      const sources=codeSources(cells);
      const key=JSON.stringify(sources);
      const old=analyses.get(notebook);
      if (!retry && old?.key===key) return old.pending;
      if (key.length>1000000) return Promise.resolve({});
      const entry={key};
      entry.pending=request('POST',sources,settings.baseUrl.replace(/\/$/,'')+'/scpy-assistant/analysis',
        {signal:AbortSignal.timeout(5000)}).catch(()=>({})).then(data=>{
          entry.result=data;
          return data;
        });
      analyses.set(notebook,entry);
      return entry.pending;
    };
    const renderSuggestions = async (study,state,notebook,locked,rescan=false,scan=null) => {
      const generation = ++scanGeneration;
      guideFirstRun(state.guides.length>0);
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
        rows = await scanNotebook(notebook,[],rescan);
      } catch {
        if (valid()) {
          suggestions.hidden = false;
          suggestions.textContent = 'Code suggestions unavailable. Link cells manually.';
        }
        return;
      }
      if (!valid()) return;
      const cells = scan?.cells || snapshot(notebook);
      const labels=cellLabels(cells);
      const analysis=await analyzeNotebook(notebook,cells,rescan);
      if (!valid()) return;
      // A linked method needs fresh AST labels even when the kernel is idle.
      if (scan && scan.analysis!==analysis && analyses.get(notebook)?.result===analysis) {
        renderWorkflow(study,state);
        return;
      }
      const paths=scan?.analysis===analysis?scan.paths:analyzedPaths(cells,analysis);
      const ignored=new Set(state.ignored);
      const excluded=new Set([...(state.excludedCells || []),...rows.filter(row=>ignored.has(row.key)).map(row=>row.id)]);
      rows=rows.filter(row=>!ignored.has(row.key));
      if (!locked && !busy && !editing && !dialog && !restoring && !closingTabs &&
          !persistence.entries.get(study.folder)?.error && pythonNotebook(notebook.model) &&
          JSON.stringify(snapshot(notebook))===JSON.stringify(cells)) {
        const automatic=automaticPaths(paths,{...state,excludedCells:excluded},analysis)
          .filter(({update})=>!update || !study.project?.trials?.some(t=>
            t.workflow?.id===update.block.id && (t.workflow.instance || null)===(update.block.instance || null)));
        if (automatic.length) {
          for (const {path,update} of automatic) linkPath(study,path,update);
          renderWorkflow(study,state);
          return;
        }
      }
      const proposed = paths.filter(path=>!alreadyLinked(path,state.guides) &&
        (rescan || (!state.manualWorkflow && !path.steps.some(s=>s.ids.some(id=>excluded.has(id))))));
      const covered = new Set(paths.filter(path=>alreadyLinked(path,state.guides) || canLinkPath(path,state,plotUpdate(path,state.guides)))
        .flatMap(path=>path.steps.flatMap(step=>step.ids)));
      const matches = [];
      for (const row of rows) {
        if (covered.has(row.id) || !rescan && (state.manualWorkflow || excluded.has(row.id))) continue;
        const {guide,target,id} = row;
        const source = guideInventory.find(g=>g.id===guide);
        const instances = state.guides.filter(block=>block.id===guide);
        if (!source || (!instances.length && !hasCellTemplates(source)) || instances.length>1 || (!instances.length && state.guides.length>=8)) continue;
        const block = instances[0];
        const ids = block?.cell_links?.[target] || [];
        if (ids.includes(id) || ids.length>=32) continue;
        const plan = workflowChoices(block || {id:guide,steps:source.steps.map(text=>({text,enabled:true}))},source,targets);
        const step = plan.choices.find(([key])=>key===target)?.[1];
        if (plan.original && step) matches.push({row,block,source,step});
      }
      suggestions.replaceChildren();
      suggestions.hidden = !matches.length && !rescan && !proposed.length;
      for (const path of proposed) {
        const update=plotUpdate(path,state.guides);
        const action=(label,style,reviewDetails)=>{
          const button=element('button',style,label);
          button.disabled=locked;
          button.onclick=()=>{if (valid()) void addPath(study,state,notebook,cells,path,reviewDetails);};
          return button;
        };
        if (update) {
          suggestions.append(action('Review new plot'+(update.insertions.length===1?'':'s')+' · '+path.name,'scpy-path-button',true));
          continue;
        }
        const overlapping=state.guides.some(block=>{
          const linked=new Set(Object.values(block.cell_links || {}).flat());
          return path.steps.some(step=>step.ids.some(id=>linked.has(id)));
        });
        if (overlapping) {
          suggestions.append(action('Review overlapping method · '+workflowPreview(path).title,'scpy-path-button',true));
          continue;
        }
        const {title,labels}=workflowPreview(path);
        const card=element('section','scpy-detected-workflow');
        const steps=element('ol');
        for (const label of labels) steps.append(element('li','',label));
        card.append(element('div','scpy-assistant-muted','Detected method'),
          element('strong','',title),steps);
        if (canLinkPath(path,state,update)) {
          card.append(element('div','scpy-assistant-muted','Add this method to link its steps to notebook cells. No code runs.'),
            action('Add to workflow','scpy-assistant-primary',false));
        } else card.append(element('div','','This method exceeds the study limits.'));
        card.append(action('Review details…','scpy-quiet',true));
        suggestions.append(card);
      }
      if (rescan && proposed.length) suggestions.scrollIntoView({block:'nearest'});
      if (!matches.length && proposed.length) return;
      if (suggestions.hidden) return;
      const details = element('details','scpy-suggestions');
      details.open = view.open && (!proposed.length || rescan);
      details.ontoggle = () => {if (details.isConnected) view.open = details.open;};
      details.append(element('summary','', (proposed.length?'Other suggested steps (':'Suggested steps (')+matches.length+')'),
        element('div','scpy-assistant-muted',matches.length ? 'Detected in code · Execution not checked' :
          'No new links detected. You can still link cells manually.'));
      const reads = readHints(notebook);
      for (const {row,block,source,step} of matches.slice(0,view.limit)) {
        const card = element('div','scpy-suggestion');
        const go = element('button','scpy-quiet',labels[row.index]);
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
        const hint = row.guide==='general-import' && row.target==='step-0' &&
          readHint(reads,{cell_links:{'step-0':[row.id]}});
        const text = hint ? hint.variable+' = '+hint.reader+'(…)':row.call;
        card.append(element('strong','',methodName(source)),element('div','',step.label),element('code','',text));
        if (hint?.path) card.append(element('div','scpy-read-path',hint.path));
        card.append(actions);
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
    const browseSource = study => chooseData(study, values =>
      request('POST',values,settings.baseUrl.replace(/\/$/,'')+'/scpy-assistant/directories'));
    const importDrafts = new WeakMap();
    const importControls = (detail,study,state,block,key,notebook,locked) => {
      const reading = key === 'step-0';
      const linked = block.cell_links?.['step-0'] || [];
      const hint = (linked.length || !state.ignored?.length) && readHint(readHints(notebook),block);
      const draft = importDrafts.get(block) || {
        reader:'auto'
      };
      importDrafts.set(block,draft);
      if (reading && hint && locateCell(notebook,hint.id)===hint.index) {
        const label=cellLabels(notebook.model.cells)[hint.index];
        const info = element('div','scpy-read-hint');
        info.append(element('strong','','Detected in '+label),
          element('code','',hint.variable+' = '+hint.reader+'(…)'),
          element('div','scpy-read-path',hint.path || 'Path determined at runtime'),
          element('div','scpy-assistant-muted','From notebook code · Execution not checked'));
        if (!linked.includes(hint.id)) {
          const link = element('button','scpy-quiet','Link '+label);
          link.disabled = locked;
          link.onclick = () => {
            if (busy || selected()!==study || activeNotebook(study)!==notebook ||
                readHint(readHints(notebook),block)?.id!==hint.id || !linkCell(block,key,hint.id)) return;
            activeGuides.changed(study.folder);
            renderWorkflow(study,state);
          };
          info.appendChild(link);
        }
        detail.appendChild(info);
      }
      const area = element('div','scpy-import-controls');
      const field = (label,input) => {
        const node = element('label','scpy-study-field',label);
        input.disabled = locked;
        node.appendChild(input);
        area.appendChild(node);
      };
      const path = element('input');
      if (reading) {
        path.value = draft.path ?? (state.selectedDataset?.path === 'studies' ? '' : state.selectedDataset?.path || '');
        path.placeholder = 'Browse or paste a server path';
        path.oninput = () => {draft.path = path.value;};
        field('File or acquisition folder',path);
        const browse = element('button','scpy-quiet','Browse…');
        browse.disabled = locked;
        browse.onclick = () => run(async()=>{
          const source = await browseSource(study);
          if (!source || selected()!==study) return;
          draft.path = source;
          status.textContent = summary;
        });
        area.appendChild(browse);
        const reader = element('select');
        for (const [id,label] of [['auto','Automatic detection'],['omnic','OMNIC'],['jcamp','JCAMP-DX'],
            ...(nmr ? [['fid','Bruker TopSpin · fid'],['ser','Bruker TopSpin · ser']] : [])]) {
          reader.appendChild(new Option(label,id));
        }
        reader.value = draft.reader;
        reader.onchange = () => {draft.reader = reader.value;};
        field('Reader',reader);
      }
      const variable = element('input');
      variable.value = draft.variable ?? (hint?.variable || state.datasetVariable || 'X');
      variable.maxLength = 63;
      field(reading ? 'Output variable' : 'Dataset variable',variable);
      const filename = element('input');
      if (key === 'step-3') {
        filename.value = draft.filename ?? variable.value+'.scp';
        filename.oninput = () => {draft.filename = filename.value;};
        field('Filename in results/',filename);
      }
      variable.oninput = () => {
        draft.variable = variable.value;
        if (draft.filename === undefined) filename.value = variable.value+'.scp';
      };
      const preview = element('button','scpy-assistant-primary',
        block.cell_links?.[key]?.length ? 'Preview alternative…' : 'Preview code…');
      preview.disabled = locked || !notebook || block.cell_links?.[key]?.length >= 32;
      preview.onclick = () => run(async()=>{
        const widget = app.shell.currentWidget;
        const anchor = notebook.activeCell?.model?.id;
        const current = () => selected()===study && activeNotebook(study)===notebook &&
          app.shell.currentWidget===widget && state.guides.includes(block) && block.target===key;
        if (!current() || locateCell(notebook,anchor)<0) throw new Error('Select a notebook cell first.');
        const sourcePath = path.value.trim();
        const values = {study:study.folder,study_id:study.study_id,recipe:key,variable:variable.value.trim(),
          ...(reading ? {path:sourcePath,reader:draft.reader,source:/^(?:[A-Za-z]:[\\/]|[\\/]|~[\\/])/.test(sourcePath)?'server':'browser'} : {}),
          ...(key==='step-3' ? {filename:filename.value.trim()} : {})};
        const plan = await request('POST',values,settings.baseUrl.replace(/\/$/,'')+'/scpy-assistant/selected-data');
        if (!current()) return;
        const body = new Widget({node:element('div','scpy-guide-dialog')});
        body.node.append(element('p','', 'Insert after '+cellLabels(notebook.model.cells)[locateCell(notebook,anchor)]+' in '+study.title+
          '. Review and run the new cell yourself.'),element('pre','scpy-data-preview',plan.code));
        if (reading) body.node.append(element('p','', 'Running this cell assigns '+values.variable+' and replaces any previous value.'));
        const answer = await showDialog({title:importLabels[Number(key.slice(5))],body,
          buttons:[Dialog.cancelButton(),Dialog.okButton({label:'Insert cell'})]});
        if (!answer.button.accept || !current()) return;
        const index = insertWorkflowCell(widget,study,block,key,anchor,plan);
        if (reading) delete draft.variable;
        activeGuides.changed(study.folder);
        status.textContent = cellLabels(notebook.model.cells)[index]+' inserted and linked. Run it when ready.';
        await notebook.scrollToItem(index,'center');
      });
      area.appendChild(preview);
      if (!notebook) area.appendChild(element('div','scpy-assistant-muted','Open the study notebook first.'));
      if (reading && hint && !draft.path && !state.selectedDataset?.path) {
        const alternate = element('details','scpy-study-more');
        alternate.open = !!draft.open;
        alternate.append(element('summary','','Read another file…'),area);
        alternate.ontoggle = () => {if (alternate.isConnected) draft.open = alternate.open;};
        detail.appendChild(alternate);
      } else detail.appendChild(area);
    };
    const previewWorkflow = (study,state,notebook,missingOnly) => run(async()=>{
      const widget = app.shell.currentWidget;
      const guides = [...state.guides];
      const signature = JSON.stringify(guides);
      const current = () => selected()===study && activeNotebook(study)===notebook &&
        app.shell.currentWidget===widget && guides.every((block,i)=>state.guides[i]===block) &&
        JSON.stringify(state.guides)===signature;
      if (!current()) return;
      const methods = guides.map(block=>({
        block,title:methodName(block),draft:importDrafts.get(block),
        ...workflowChoices(block,guideInventory.find(g=>g.id===block.id),targets)
      }));
      const source = {path:state.selectedDataset?.path==='studies'?'':state.selectedDataset?.path,
        variable:state.datasetVariable};
      const plan = await planWorkflow(notebook,methods,source,async values=>{
        const result = await request('POST',{...values,study:study.folder,study_id:study.study_id},
          settings.baseUrl.replace(/\/$/,'')+'/scpy-assistant/selected-data');
        if (result.study_id!==study.study_id || result.notebook!==study.notebook) {
          throw new Error('The study changed. Refresh the study list.');
        }
        return result.code;
      });
      if (!current() || !await reviewWorkflow(plan,missingOnly,study.title)) return;
      if (!current()) throw new Error('The active workflow changed. Preview it again.');
      const count = insertWorkflow(widget,study,plan);
      if (!count) return;
      activeGuides.changed(study.folder);
      status.textContent = count+' cells inserted. Run them when ready.';
      await notebook.scrollToItem(notebook.activeCellIndex,'center');
    });
    const inspector=studyInspector(app,restorer,assistantIcon,showInspector,{
      show:showCell, run:()=>restoreRun.click(), notes:()=>notes.click(),
      limits:(study,notebook,ref)=>{
        if (busy || selected()!==study || activeNotebook(study)!==notebook) throw Error('Return to the study notebook.');
        return inspectPlotLimits(app.shell.currentWidget,ref);
      },
      api:(study,notebook,query)=>{
        if (busy || selected()!==study || activeNotebook(study)!==notebook) throw Error('Return to the study notebook.');
        return inspectApi(app.shell.currentWidget,query);
      },
      phase:(study,notebook,cell,name,call)=>{
        if (!busy && selected()===study && activeNotebook(study)===notebook) {
          const widget=app.shell.currentWidget;
          const apply=async(proposal,current)=>{
            const target=variantTarget(widget,study,null,null,cell.id,()=>current() && !busy &&
              widget.sessionContext.session?.kernel?.status==='idle');
            if (target.before!==cell.source) throw Error('Cell changed. Reopen the phase tool.');
            const send=values=>branchRequest(study,{fitId:cell.id},values);
            const {revision}=await send({action:'list'});
            await target.apply(proposal,values=>send({...values,revision,action:'append'}));
            Notification.info('Phase settings updated. Check any plot legend that shows the phase angle.',{autoClose:8000});
          };
          openPhase(app,widget,name,cell.id,cell.source,call,apply);
        }
      },
      compare:()=>compareRuns.click(), history:()=>historyButton.click(),
      project:()=>{app.shell.activateById(panel.id); projectView.click();},
      save:study=>transfer(study,null),
      count:async study=>{await savingRuns; return (await workflowHistory(study,{action:'run_index'})).total;},
      readNotes:async study=>manager.findWidget(study.notes)?.context?.model?.toString() ??
        (await app.serviceManager.contents.get(study.notes,{type:'file',format:'text',content:true})).content
    });
    const renderWorkflow = (study, state) => {
      const locked = busy || !persistence.entries.get(study.folder)?.loaded;
      const trials = validProject(study.project) ? study.project.trials || [] : [];
      const notebook = activeNotebook(study);
      observeNotebook(notebook);
      const labels=cellLabels(notebook?.model?.cells);
      const scan=notebook ?
        executionEvidence(snapshot(notebook),notebook.model.cells) : null;
      runButtons.replaceChildren();
      orderNotice.replaceChildren();
      executionTools.hidden=!scan;
      editorTools.hidden=!scan;
      if (scan) {
        compareRuns.disabled=locked;
        compareRuns.onclick=()=>run(async()=>{
          await savingRuns;
          const {versions}=await workflowHistory(study,{action:'runs'});
          const body=new Widget({node:versions.length ? comparisonView(element,versions,true,restoreRunCopy(study)) :
            element('p','','Run cells in Workflow or enable JupyterLab and MCP runs for comparison. Earlier PCA displays remain under the linked fit.')});
          await showDialog({title:'Compare notebook runs',body,buttons:[Dialog.cancelButton({label:'Close'})]});
        });
        const action=(label,indices,clean=false)=>{
          const button=element('button',indices===scan.remaining && indices.length?'scpy-assistant-primary':'',label+'…');
          button.disabled=locked || !indices.length;
          button.title=indices.map(i=>labels[i]).join(', ');
          button.onclick=()=>run(()=>{
            // The editor can still be within its change debounce interval.
            const live=snapshot(notebook);
            const selectedIndices=clean?runRange(live):indices===scan.remaining?
              executionEvidence(live,notebook.model.cells).remaining:runRange(live,notebook.activeCellIndex);
            return runNotebook(study,notebook,live,selectedIndices,{clean});
          });
          runButtons.append(button);
        };
        action('Run remaining cells ('+scan.remaining.length+')',scan.remaining);
        action('Run from here',runRange(scan.cells,notebook.activeCellIndex));
        const all=runRange(scan.cells);
        action('Clean run',all,true);
        restoreRun.disabled=later.disabled=locked;
        restoreRun.onclick=all.length ? ()=>run(()=>{
          const live=snapshot(notebook);
          return runNotebook(study,notebook,live,runRange(live));
        }) : null;
        later.onclick=()=>dismissRestore?.();
        updateRestore();
      }
      const cached=notebook && analyses.get(notebook);
      if (scan && cached?.result && cached.key===JSON.stringify(codeSources(scan.cells))) {
        scan.analysis=cached.result;
        scan.paths=analyzedPaths(scan.cells,scan.analysis);
      }
      const evidence=scan?.evidence;
      const locationFor=stepLocations(scan?.cells || []);
      const fitsByBlock=new Map();
      let changed=false;
      if (scan) for (const block of state.guides) {
        if (block.id!=='custom') continue;
        const fits=currentFits(scan,block);
        fitsByBlock.set(block,fits);
        for (const [key,fit] of fits) {
          const step=block.steps[Number(key.slice(5))];
          if (step.generated_fit===true && scan.analysis && !locked && !dialog && !editing && stepExecution(fit.ids,evidence)==='Run recorded' && step.text!==fit.text) {
            step.text=fit.text;
            changed=true;
          }
        }
      }
      if (changed) activeGuides.changed(study.folder);
      renderCell(study,state,notebook,locked,labels);
      if (!targetCard.hidden) void renderSuggestions(study,state,notebook,locked,false,scan);
      else {
        scanGeneration++;
        guideFirstRun(false);
      }
      autoDetect.checked=!state.manualWorkflow;
      autoDetect.disabled=locked;
      autoDetect.onchange=()=>{
        if (selected()!==study || busy) return;
        state.manualWorkflow=!autoDetect.checked;
        activeGuides.changed(study.folder);
        renderWorkflow(study,state);
      };
      resetWorkflow.hidden = !state.guides.length && !state.ignored?.length && !state.excludedCells?.length;
      const full = state.guides.length >= 8;
      organizeAll.disabled=locked || !notebook || !pythonNotebook(notebook.model);
      historyButton.disabled=locked || !notebook;
      historyButton.onclick=()=>restoreLayout(study,notebook);
      organizeAll.onclick=()=>organizeCell(study,notebook);
      previewTools.hidden = !state.guides.length;
      previewNotebook.disabled = generateMissing.disabled = locked || !notebook;
      previewNotebook.onclick = () => previewWorkflow(study,state,notebook,false);
      generateMissing.onclick = () => previewWorkflow(study,state,notebook,true);
      addMethod.disabled = locked || full;
      hint.hidden = !!state.guides.length && !full;
      hint.textContent = full ? 'Eight methods added. Edit a method to add more steps.'
        : state.manualWorkflow ? 'Automatic linking is off. Open Workflow tools to turn it on or analyze the notebook once.'
        : 'Recognized methods appear here automatically. You can also add a method yourself.';
      inspector({study,notebook,scan,labels,locked,runQueue:savingRuns});
      let ordinal=0;
      blocks.replaceChildren();
      for (const [position, block] of state.guides.entries()) {
        const method = element('details', 'scpy-method');
        method.open = expanded.has(block);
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
        const fits=fitsByBlock.get(block);
        const histories=new Map();
        if (fits) {
          if (!displayedRuns.has(notebook)) displayedRuns.set(notebook,new Map());
          for (const [key,fit] of pcaHistoryFits(scan,block)) {
            const branch=pcaBranch(scan.cells,block,fit.ids[0]);
            if (!branch) continue;
            if ([branch.index,...branch.plots].every(i=>evidence.get(scan.cells[i].id)==='Run recorded')) {
              displayedRuns.get(notebook).set(branch.fitId,captureBranch(branch,scan.cells,notebook.model.cells));
            }
            histories.set(key,historyPanel(study,notebook,branch,locked,block.target===key));
          }
        }
        const history = trials.filter(t => t.workflow?.id === block.id &&
          (t.workflow.instance || null) === (block.instance || null)).reverse();
        const choose = key => {
          expanded.add(block);
          if (key) activeGuides.focus(study.folder, block, key);
          else activeGuides.clearTarget(study.folder);
          const target=key && locationFor(block.cell_links?.[key] || []);
          if (target && activeNotebook(study)===notebook) {
            revealCell(study,target.cell.id).catch(error=>Notification.warning(error.message));
          }
          renderWorkflow(study, state);
          blocks.children[position].querySelector(key ? `button[value="${key}"]` : 'summary')?.focus();
        };
        const currentLabel = choices.find(([key]) => key === block.target)?.[1].label;
        // Historic records retain their original index. A unique step label
        // within the same method instance can follow a reordered step.
        const sameStep=label=>label===currentLabel || (fitIdentity(currentLabel) && fitIdentity(label)===fitIdentity(currentLabel));
        const linked = trial => !!currentLabel && sameStep(trial.workflow.step) &&
          (trial.workflow.target===block.target || (block.instance &&
            block.steps.filter(step=>sameStep(step.text)).length===1));
        heading.appendChild(element('span','scpy-step-count', ' · '+choices.length+(choices.length===1?' step':' steps')));
        const marked = choices.filter(([key]) => block.progress?.[key] === 'done').length;
        if (marked) heading.appendChild(element('span','scpy-step-count', ` · ${marked} done`));
        if (choices.length && !block.target) {
          list.appendChild(element('div','scpy-assistant-muted','Select a step to show its linked cell. No code runs.'));
        }
        let section='';
        for (const [i, [key, step]] of choices.entries()) {
          const active = block.target === key;
          const recipe = original && block.id==='general-import' && key==='step-'+i && importLabels[i];
          const ids = block.cell_links?.[key] || [];
          const location=locationFor(ids);
          const otherSections=new Map();
          if (block.id==='custom') for (const id of ids) {
            const linked=locationFor([id]);
            if (linked?.cell.type==='code' && linked.section && linked.section!==location?.section &&
                !otherSections.has(linked.section)) otherSections.set(linked.section,linked);
          }
          const title=block.id==='custom' && location?.section;
          if (title && title!==section) list.append(element('div','scpy-step-section',title));
          section=title;
          const fit=block.steps?.[Number(key.slice(5))]?.generated_fit &&
            scan?.analysis?.fits?.filter(f=>ids.includes(scan.cells[f.index]?.id));
          const name=fit?.length===1 && fit[0].variable;
          const read=location && scan.analysis?.operations?.find(o=>o.index===location.index)?.details
            ?.find(c=>c.outputs && /\.read(?:_\w+)?$/.test(c.name));
          const caption=recipe || (read && step.label.startsWith('Read '+read.output+' ·') ?
            'Read '+read.outputs.join(', ') : workflowStepLabel(block,key,step.label,fits));
          const button = element('button', '', name ? caption+' · '+name : caption);
          button.value = key;
          button.dataset.letter=stepLetter(++ordinal);
          button.disabled = locked;
          button.setAttribute('aria-pressed', String(active));
          button.title = active ? 'Deselect this step' : location ? 'Show '+labels[location.index]+' without running it.' : 'Set the current step without running cells.';
          button.onclick = () => choose(active ? null : key);
          const count = block.cell_links?.[key]?.length;
          const execution=block.id==='custom' && stepExecution(block.cell_links?.[key],evidence);
          if (execution) {
            const badge=element('span','scpy-step-mark',runLabel(execution));
            badge.title='Notebook execution record only. Check the execution order above this cell.';
            if (location && evidence?.get(location.cell.id)==='Run recorded' &&
                diagnostics(notebook.model.cells.get(location.index)).converged===false) {
              badge.textContent='ALS not converged';
              badge.classList.add('scpy-warning');
            }
            button.appendChild(badge);
          }
          if (count && !active && !execution) button.appendChild(element('span','scpy-step-mark',count + (count===1?' cell':' cells')));
          const mark = block.progress?.[key];
          if (mark && !active) button.appendChild(element('span','scpy-step-mark',mark === 'done' ? '✓ Done' : 'Skipped'));
          list.appendChild(button);
          if (histories.has(key)) list.append(histories.get(key));
          if (!active) continue;
          const detail = element('div','scpy-step-detail');
          if (mark || (!execution && !(block.id==='custom' && count && !notebook))) {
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
          } else if (!notebook || execution==='To rerun') {
            detail.appendChild(element('div','scpy-assistant-muted',!notebook ?
              'Open the study notebook to see execution records.' :
              'Earlier code changed, did not run or ran out of order. Run remaining cells to update this result.'));
          }
          if (location?.cell.type==='code') {
            const {index}=location;
            const calls=scan.analysis?.operations?.find(op=>op.index===index)?.details || [];
            const facts=stepFacts(calls,location.cell.source);
            const displayFor=linked=>evidence.get(linked.cell.id)==='Run recorded'
              ? resultLines(notebook.model.cells.get(linked.index),linked.cell.source) : [];
            const display=displayFor(location);
            if (display.length) facts.push(['Notebook output',display.join('\n')]);
            if (facts.length) {
              const card=element('dl','scpy-step-facts');
              for (const [label,value] of facts) card.append(element('dt','',label),element('dd','',value));
              detail.append(card);
            }
            for (const [heading,linked] of otherSections) {
              const jump=element('button','scpy-quiet scpy-section-link',heading+' →');
              jump.disabled=locked;
              jump.title='Show '+labels[linked.index]+' without running it.';
              jump.onclick=()=>showCell(study,linked.cell.id);
              detail.append(jump);
              const values=displayFor(linked);
              if (values.length) {
                const card=element('dl','scpy-step-facts');
                card.append(element('dt','','Notebook output'),element('dd','',values.join('\n')));
                detail.append(card);
              }
            }
          }
          const tip = step.requires || (original && stepTips[block.id]?.[i]);
          if (tip) detail.appendChild(element('div','scpy-step-tip',tip));
          if (recipe) importControls(detail,study,state,block,key,notebook,locked);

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
          const technical=ids.length ? element('details','scpy-step-links') : detail;
          if (ids.length) {
            technical.open=!location;
            technical.append(element('summary','', 'Cell links and calls ('+ids.length+')'));
            detail.append(technical);
          }
          const activeId = notebook?.activeCell?.model?.id;
          const activeIndex = locateCell(notebook,activeId);
          if (activeIndex >= 0 && !ids.includes(activeId)) {
            const attach = element('button','scpy-quiet',ids.length >= 32 ? '32 cells linked' : 'Link to this step · '+labels[activeIndex]);
            attach.title = 'Link the selected notebook cell to this step so you can return to it later. No code runs.';
            attach.disabled = locked || ids.length >= 32;
            attach.onclick = () => {
              if (selected() !== study || activeNotebook(study)?.activeCell?.model?.id !== activeId ||
                  locateCell(notebook,activeId) < 0 || !linkCell(block,key,activeId)) return;
              activeGuides.changed(study.folder);
              renderWorkflow(study,state);
            };
            technical.appendChild(attach);
          }
          for (const id of ids) {
            const index = locateCell(notebook,id);
            const row = element('div','scpy-method-actions');
            const caption = index >= 0 ? 'Go to '+labels[index] : notebook ? 'Cell missing or ambiguous' : 'Open linked cell';
            const record=execution && evidence.get(id);
            const go = element('button','scpy-quiet',caption);
            if (record && index>=0 && ids.length>1) row.appendChild(element('span','scpy-step-mark',runLabel(record)));
            go.disabled = locked || (!!notebook && index < 0);
            go.onclick = () => showCell(study,id);
            const remove = element('button','scpy-quiet','Unlink');
            remove.title = 'Remove this bookmark and keep the notebook cell.';
            remove.disabled = locked;
            remove.onclick = () => {
              excludeCells(state,[id]);
              unlinkCell(block,key,id);
              activeGuides.changed(study.folder);
              renderWorkflow(study,state);
            };
            row.append(go,remove);
            technical.appendChild(row);
            const op=scan?.analysis?.operations?.find(item=>item.index===index);
            if (!op?.details?.length) continue;
            const group=element('details','scpy-operation-list');
            group.append(element('summary','', 'Calls in this cell ('+op.details.length+(op.truncated?'+':'')+')'),
              element('div','scpy-assistant-muted','Detected in code. Select a call to highlight its lines.'));
            for (const call of op.details) {
              const lines=call.start===call.end?'L'+call.start:'L'+call.start+'–'+call.end;
              const caption=(call.output?call.output+' = ':'')+call.name+'('+call.arguments+')';
              const jump=element('button','scpy-quiet',lines+' · '+caption);
              jump.title='Show these lines without running the cell';
              jump.disabled=locked;
              jump.onclick=()=>showCell(study,id,{...call,source:scan.cells[index].source});
              group.append(jump);
              if (call.repeated) group.append(element('div','scpy-assistant-muted','Inside a comprehension'));
              const def=call.definition;
              const target=def && scan.cells[def.index];
              if (target) {
                const link=element('button','scpy-quiet','↳ Definition · '+labels[def.index]+' · L'+def.start);
                link.disabled=locked;
                link.onclick=()=>showCell(study,target.id,{...def,source:target.source});
                group.append(link);
              }
            }
            technical.appendChild(group);
          }

          const actions=element('div','scpy-method-actions scpy-trial-actions');
          const codeIds=ids.filter(id=>{
            const index=locateCell(notebook,id);
            return index>=0 && notebook.model.cells.get(index).type==='code';
          });
          if (codeIds.length) {
            const picker=element('select','');
            picker.setAttribute('aria-label','Cell for variant');
            for (const id of codeIds) picker.append(new Option(labels[locateCell(notebook,id)],id));
            if (codeIds.includes(activeId)) picker.value=activeId;
            if (codeIds.length>1) actions.append(picker);
            const variant=element('button','scpy-quiet','Try a variant…');
            variant.disabled=locked;
            variant.onclick=()=>tryVariant(study,state,block,key,notebook,picker.value,picker.selectedOptions[0].text);
            actions.append(variant);
          }
          const record=element('button','scpy-quiet','Save to Project…');
          record.disabled=locked || !notebook;
          record.title='Keep selected datasets, a notebook run and your observations in Project.';
          record.onclick=()=>transfer(study,null,{block,key});
          actions.append(record);
          const related=history.filter(linked);
          if (related.length && trials.length>1) {
            const compare=element('button','scpy-quiet','Compare trials…');
            compare.disabled=locked;
            compare.onclick=()=>openHistory(related[0].id);
            actions.append(compare);
          }
          detail.append(actions);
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
        if (notebook && block.cell_links) {
          const cells=scan?.cells || snapshot(notebook);
          const moves=cellOrder(cells,choices,block.cell_links);
          const split=moves && !moves.length && sharedOrder(cells,choices,block.cell_links);
          if (!moves || split?.reason) {
            actions.append(element('p','scpy-assistant-muted',split?.reason || 'Check missing or ambiguous cell links before changing the notebook order.'));
          } else if (moves.length || split) {
            const problem=element('div','scpy-order-problem');
            const reason=split ? labels[split.index]+' masks the data before plotting.' :
              'Linked cells are in a different order.';
            problem.append(element('strong','',methodName(block)+' · Order differs'),element('div','',reason));
            const reorder=element('button','',split?'Split cell and reorder…':'Apply workflow order…');
            reorder.disabled=locked;
            reorder.onclick=()=>run(async()=>{
              const widget=app.shell.currentWidget;
              const original=JSON.stringify(block);
              const body=new Widget({node:element('div','scpy-notebook-preview')});
              const preview=element('div','scpy-preview-list');
              if (split) {
                for (const [i,source] of [split.read,...split.plots,split.mask].entries()) {
                  const part=element('section','scpy-preview-existing');
                  const caption=i===0?'Read data':i<=split.plots.length?'Plot before masking':'Apply mask';
                  part.append(element('strong','',caption),element('pre','',source));
                  preview.append(part);
                }
              }
              for (const {from,to} of moves) {
                const part=element('section','scpy-preview-existing');
                part.append(element('strong','',labels[from]+' → '+labels[to]),element('pre','',cells[from].source));
                preview.append(part);
              }
              body.node.append(element('p','',split ?
                labels[split.index]+' contains both the read and mask. Split it to plot unmasked spectra. Existing outputs reflect the old order. Run the cells again yourself.' :
                'Move linked code cells to follow the method. Markdown and other cells stay in place. Shared cells move once, at their first step. Check headings and dependencies before running.'),preview);
              const result=await showDialog({title:'Reorder notebook cells?',body,
                defaultButton:0,buttons:[Dialog.cancelButton(),Dialog.okButton({label:split?'Split and reorder':'Move cells'})]});
              if (!result.button.accept) return;
              if (selected()!==study || activeNotebook(study)!==notebook || app.shell.currentWidget!==widget ||
                  !state.guides.includes(block) || JSON.stringify(block)!==original) throw Error('Workflow changed. Review again.');
              if (split) {
                splitForPlots(widget,study,cells,block,split);
                activeGuides.changed(study.folder);
                status.textContent='Cells split and linked. Run the notebook from the read cell to refresh the plots.';
                await persistence.flush(study.folder);
                await notebook.scrollToItem(split.index,'center');
                return;
              }
              applyCellOrder(widget,study,cells,moves);
              status.textContent='Cells moved. Execution order and outputs still reflect the previous run.';
            });
            problem.append(reorder);
            orderNotice.append(problem);
            heading.append(element('span','scpy-step-count',' · Order differs'));
            for (const button of list.querySelectorAll('button[value^="step-"]')) {
              const ids=block.cell_links[button.value] || [];
              const linked=cells.flatMap((cell,i)=>cell.type==='code' && ids.includes(cell.id)?[labels[i]]:[]);
              if (!linked.length) continue;
              const badge=button.querySelector('.scpy-step-mark');
              if (badge?.textContent==='Executed') badge.textContent=linked.join(', ');
              else if (!badge) button.append(element('span','scpy-step-mark',linked.join(', ')));
            }
          }
        }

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
    const processing=element('div','');
    guideCard.insertBefore(processing,activateGuide);
    let insertProcessing;
    function previewProcessing(method) {
      processing.replaceChildren();
      insertProcessing=null;
      const study=selected();
      const notebook=study && activeNotebook(study);
      const widget=app.shell.currentWidget;
      const index=notebook?.activeCellIndex;
      if (!notebook?.activeCell) {
        guideGoal.textContent='Select a cell in the study notebook first.';
        activateGuide.disabled=true;
        return;
      }
      const cells=snapshot(notebook);
      const defaults=nmrDefaults(method,cells,index);
      const options=nmrMethods[method];
      guideGoal.textContent=options.hint;
      const inputs={};
      const preview=element('pre','scpy-data-preview');
      const refresh=()=>{
        try {
          const values=Object.fromEntries(Object.entries(inputs).map(([k,v])=>[k,v.value.trim()]));
          values.experiment=inputs.experiment?.checked;
          const code=nmrCode(method,values);
          preview.textContent=code;
          activateGuide.disabled=busy;
          insertProcessing=async()=>{
            if (study!==selected() || notebook!==activeNotebook(study) || widget!==app.shell.currentWidget ||
                JSON.stringify(snapshot(notebook))!==JSON.stringify(cells) || activeGuides.forStudy(study.folder).guides.length>=8)
              throw Error('The notebook or workflow changed. Reopen Add method.');
            const draft={target:'step-0'};
            const at=insertWorkflowCell(widget,study,draft,'step-0',cells[index].id,
              {study_id:study.study_id,notebook:study.notebook,code});
            const block=activeGuides.append(study.folder,{id:'custom',title:options.title,
              steps:[values.input+' → '+values.output]});
            block.cell_links=draft.cell_links;
            expanded.add(block);
            activeGuides.focus(study.folder,block,'step-0');
            status.textContent='Cell inserted and linked. Run it when ready.';
            await notebook.scrollToItem(at,'center');
          };
        } catch (error) {
          insertProcessing=null;
          activateGuide.disabled=true;
          preview.textContent=error.message;
        }
      };
      for (const [key,label,value] of [['input','Input variable',defaults.input],
        ['output','Output variable',defaults.output],...options.fields]) {
        const field=element('label','scpy-study-field',label);
        const input=inputs[key]=document.createElement('input');
        if (key==='size') input.placeholder='e.g. 64K, 64 * 1024 or 65536';
        input.value=value;
        input.oninput=refresh;
        field.append(input);
        processing.append(field);
      }
      if (method==='fft') {
        const label=element('label','');
        const box=inputs.experiment=document.createElement('input');
        box.type='checkbox';
        box.checked=defaults.experiment;
        box.onchange=refresh;
        label.append(box,' Input is an NMR Experiment (use process without apodization or phasing)');
        processing.append(label);
      }
      processing.append(element('p','','Insert after '+cellLabels(cells)[index]+'. Review variable names before running. Nothing runs now.'),preview);
      refresh();
    }
    const currentGuide = () => guideInventory.find(item => item.id === (editing?.guide.id || guides.value));
    const renderGuide = () => {
      const guide = currentGuide();
      const fromNotebook = !editing && guides.value === 'notebook';
      const free = (editing?.guide.id || guides.value) === 'custom';
      custom.hidden = !free || !!editing;
      const process=!editing && Object.hasOwn(nmrMethods,guides.value);
      processing.hidden=!process;
      if (!process) {
        insertProcessing=null;
        processing.replaceChildren();
      }
      guideCard.hidden = !process && !fromNotebook && !guide && (!free || !!editing);
      for (const control of [viewGuide, copyRequest, adaptGuide, validation, prerequisite]) control.hidden = process || free || fromNotebook;
      guideGoal.textContent = fromNotebook
        ? 'Find analyses such as EFA or PCA in the study notebook. Review detected steps before adding them. No cells will run.'
        : free ? 'Describe a step to track manually. You can link a notebook cell later.'
        : guide && !editing ? importLabels.join(' → ') : guide?.goal || '';
      validation.textContent = guide ? `${guide.status === 'source_checked' ? 'Sources checked' : 'Source check: ' + guide.status} · ${guide.execution_status === 'not_run' ? 'Not executed in this delivery' : 'Execution status: ' + guide.execution_status}` : '';
      prerequisite.textContent = guide ? 'Workspace check: ' + guide.prerequisites.reason : '';
      prerequisite.dataset.state = guide?.prerequisites.state || '';
      viewGuide.disabled = copyRequest.disabled = !guide || busy;
      const repeated = guide && selected() && activeGuides.forStudy(selected().folder).guides.some(item => item.id === guide.id);
      activateGuide.hidden = !!editing;
      activateGuide.disabled = !selected() || busy || (fromNotebook
        ? !activeNotebook(selected()) : !(guide || (free && custom.value.trim())));
      if (fromNotebook && activateGuide.disabled) guideGoal.textContent = 'Open the study notebook first.';
      activateGuide.textContent = fromNotebook ? 'Analyze notebook' : repeated ? 'Add another occurrence' : 'Add to workflow';
      adaptGuide.disabled = !guide || !selected() || busy;
      guides.disabled = busy;
      if (process) {
        activateGuide.textContent='Insert cell and link step';
        previewProcessing(guides.value);
      }
    };
    const populateGuides = () => {
      guides.replaceChildren(new Option('From notebook', 'notebook'));
      for (const item of guideInventory.filter(hasCellTemplates)) {
        guides.add(new Option(methodName(item), item.id));
      }
      for (const [key,method] of Object.entries(nmrMethods)) guides.add(new Option(method.title,key));
      guides.add(new Option('Custom step… (manual)','custom'));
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
      showInspector.disabled = !item;
      open.disabled = notes.disabled = !item || busy;
      data.disabled = !item || busy || !persistence.entries.get(item.folder)?.loaded;
      copyContext.disabled = !item || busy;
      trashStudy.disabled=resetWorkflow.disabled=busy || !item?.study_id || !persistence.entries.get(item.folder)?.loaded;
      renderActiveContext();
      trashStudy.hidden = notes.hidden = data.hidden = !item;
      create.disabled = refresh.disabled = select.disabled = busy;
      renderGuide();
    };
    const request = async (method = 'GET', value, url = endpoint, options = {}) => {
      const response = await ServerConnection.makeRequest(url, {
        ...options, method, ...(value === undefined ? {} : {body: JSON.stringify(value), headers: {'Content-Type': 'application/json'}})
      }, settings);
      const result = await response.json();
      if (!response.ok) {
        const error=new Error(result.message || `Request failed (${response.status})`);
        error.status=response.status;
        throw error;
      }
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
        if(path!=='studies' && path!==study.folder && !/\.(ipynb|chat|md|json|py)$/i.test(path) && state.selectedDataset?.path!==path){
          state.selectedDataset={path};activeGuides.changed(study.folder);
        }
      }
      return state.selectedDataset||null;
    };
    let shortcutNotebook;
    function bindStudyNotebook(notebook) {
      if (shortcutNotebook===notebook) return;
      shortcutNotebook?.node.removeAttribute('data-scpy-study');
      shortcutNotebook=notebook;
      notebook?.node.setAttribute('data-scpy-study','');
    }
    function renderActiveContext() {
      const study = selected();
      if (dialog && study?.folder !== dialogStudy) dialog.resolve(0);
      bindStudyNotebook(study ? activeNotebook(study) : null);
      const models=shortcutNotebook?.model?.cells;
      for (let i=0;i<(models?.length || 0);i++) references.observe(models.get(i));
      refreshVariants();
      open.hidden = !study || !!shortcutNotebook;
      guideSection.hidden = datasetOptions.hidden = !study;
      if (!study) {
        executionTools.hidden=true;
        observeNotebook(null);
        inspector(null);
      }
      if (!study) return;
      const state = activeGuides.forStudy(study.folder);
      const saved=persistence.entries.get(study.folder);
      contextSaveStatus.textContent=saved?.message || "Loading saved context…";
      contextSaveStatus.dataset.state=saved?.error?"missing":"";
      const source = selectedFile();
      const sourceText = source?.path || study.data || 'No browsable data folder';
      dataSummary.textContent = sourceText.split(/[\\/]/).filter(Boolean).at(-1);
      dataMetadata.textContent = source ? 'Selected source · Loading is separate' : study.data_mode === 'external-path' ? 'External folder · Originals kept' : !study.data_available ? 'Folder unavailable · Check the disk or link' : study.data_mode === 'local' ? 'Study data folder' : 'Linked data · Originals kept';
      dataSummary.title = sourceText;
      dataSummary.setAttribute('aria-label', 'Data: ' + sourceText);
      const showProject = projectViews.has(study.folder);
      workflowView.setAttribute('aria-pressed',String(!showProject));
      projectView.setAttribute('aria-pressed',String(showProject));
      targetCard.hidden = showProject;
      projectCard.hidden = !showProject;
      renderWorkflow(study, state);
      if (showProject) renderProject(study);
      const chosenDataset = state.datasetChoice?.source === sourcePath(source) && state.datasetVariable;
      contextDataset.textContent = `Dataset: ${chosenDataset || 'No dataset selected'}`;
      activeList.replaceChildren();
      if (editing && study.folder === dialogStudy) {
        const guide = editing.guide;
        const details = element('div','scpy-active-guide');
        const position = editing.position;
        if (editing.remove) {
          details.append(element('p','','Apply changes to remove this method and its steps. Notebook cells will stay in place.'));
          const undo = element('button','','Undo removal');
          undo.onclick = () => { editing.remove = false; renderActiveContext(); };
          details.append(undo);
          activeList.append(details);
          inspectButton.disabled = busy;
          return;
        }
        if (guide.id==='custom') {
          const name=element('label','scpy-study-field','Method name');
          const input=element('input','');
          input.value=guide.title || 'Custom method';
          input.maxLength=120;
          input.oninput=()=>{
            guide.title=input.value.trim() || 'Custom method';
          };
          name.append(input);
          details.append(name);
        }
        details.append(element('p','scpy-assistant-muted',
          'Apply changes updates the workflow only. Review notebook cell order in Workflow before running the notebook.'));
        details.appendChild(element('p','',`Method ${position+1} of ${state.guides.length} · Cancel discards workflow edits.`));
        for (const [label, offset] of [['Move up',-1],['Move down',1]]) {
          const button = element('button','',label);
          button.disabled = position+offset < 0 || position+offset >= state.guides.length;
          button.onclick = () => {
            editing.position = position + offset;
            renderActiveContext();
          };
          details.appendChild(button);
        }
        const removeMethod = element('button','','Remove method');
        removeMethod.onclick = () => {
          editing.remove = true;
          renderActiveContext();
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
        };
        const editorNotebook=activeNotebook(study);
        const editorLabels=cellLabels(editorNotebook?.model?.cells);
        const drawSteps = () => {
          const container=element('div','scpy-treatment-steps');
          for (const [index,step] of guide.steps.entries()) {
            const row=element('div','scpy-treatment-step');
            const enabled=document.createElement('input');enabled.type='checkbox';enabled.checked=step.enabled;enabled.setAttribute('aria-label',`Enable step ${index+1}`);
            enabled.addEventListener('change',()=>{changeSteps(()=>{step.enabled=enabled.checked;});});
            const text=document.createElement('textarea');text.rows=2;text.value=step.text;text.maxLength=2000;text.setAttribute('aria-label',`Treatment step ${index+1}`);
            text.addEventListener('input',()=>{changeSteps(()=>{step.text=text.value;});});
            const indices=(guide.cell_links?.['step-'+index] || []).map(id=>locateCell(editorNotebook,id));
            const linked=indices.map(i=>editorLabels[i] || 'Missing cell');
            row.append(element('strong','',String(index+1)+(linked.length?' · '+linked.join(', '):'')),enabled,text);
            for (const [label,offset] of [['Up',-1],['Down',1]]) {
              const button=element('button','',label);
              button.disabled=index+offset<0 || index+offset>=guide.steps.length;
              button.addEventListener('click',()=>{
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
    const transfer = (study, key, focus=null) => run(async () => {
      if (selected() !== study) return;
      const checkFocus=()=>{
        if (focus && (focus.block.target!==focus.key || !activeGuides.forStudy(study.folder).guides.includes(focus.block))) {
          throw new Error('The active workflow changed. Review the trial again.');
        }
      };
      checkFocus();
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
        await savingRuns;
        const history=await workflowHistory(study,{action:'runs'}).catch(()=>null);
        const links=focus?.block.cell_links?.[focus.key] || [];
        const suggested=history ? suggestedRun(history.versions,widget.content.model.cells,links) : -1;
        const choice = await chooseSnapshots(live.objects, study, candidate, live.origins, live.diagnostics,
          !!focus,history,suggested);
        if (!choice) return;
        await persistence.flush(study.folder);
        checkFocus();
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
        if (focus) status.textContent=request.trial ? 'Trial recorded in Project.' : 'Datasets saved in Project.';
        study.project_token = result.project_token;
        const count = result.keys?.length || 1;
        messages.set(study, count === 1 ? `Saved and verified ${result.key}.` : `Saved and verified ${count} datasets together.`);
      } else {
        messages.set(study,`Loaded into ${result.variable}. Check the source and processing before reuse.`);
      }
    });
    saveDataset.onclick = () => transfer(selected());
    const chooseSnapshots = async (candidates, study, candidate, origins, proposals = [], recordTrial=false, history=null, suggested=-1) => {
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
      record.append(toggle,document.createTextNode('Include trial details'));
      const form = element('section','scpy-trial-fields');
      toggle.checked = recordTrial;
      form.hidden = !recordTrial;
      toggle.onchange = () => { form.hidden = !toggle.checked; };
      const active = activeGuides.forStudy(study.folder).guides.find(block => block.target);
      const focus = active && (targets[active.target]?.label || active.steps[Number(active.target.slice(5))]?.text);
      form.appendChild(element('p','scpy-assistant-muted', focus
        ? `Focus at save · ${methodName(active)} · ${focus}` : 'No workflow step selected.'));
      const attachment=element('select','');
      if (history?.versions.length) {
        const field=element('label','scpy-study-field','Keep a notebook run with this trial');
        attachment.append(new Option('No run attached',''));
        for (let i=history.versions.length-1;i>=0;i--) {
          const v=history.versions[i];
          const counts=v.cells.map(c=>c.count);
          const range=counts.length===1 ? counts[0] : counts[0]+'–'+counts.at(-1);
          attachment.append(new Option((i===suggested?'Suggested · ':'')+'In ['+range+'] · '+
            new Date(v.saved).toLocaleString(),String(i)));
        }
        field.append(attachment);
        const preview=element('details','');
        const update=()=>{
          preview.hidden=!attachment.value;
          preview.replaceChildren(element('summary','','Preview saved code and displays'));
          if (attachment.value) preview.append(comparisonView(element,[history.versions[Number(attachment.value)]],true));
        };
        attachment.value=suggested<0?'':String(suggested);
        attachment.onchange=update;
        update();
        form.append(field,element('p','scpy-assistant-muted',
          'Check that the run belongs to your datasets. All captured sources, including unexecuted cells, and run displays stay in results/ after history expires.'),preview);
      } else {
        form.append(element('p','scpy-assistant-muted',history?
          'No notebook run available to attach.':'History unavailable. Only datasets and trial details will be saved.'));
      }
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
        ...(attachment.value ? {run:{index:Number(attachment.value),revision:history.revision}} : {}),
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
      if (Object.hasOwn(nmrMethods,guides.value)) {
        const insert=insertProcessing;
        if (insert) {
          dialog.resolve(0);
          void run(insert);
        }
        return;
      }
      if (guides.value === 'notebook') {
        scanAfterClose = true;
        dialog.resolve(0);
        return;
      }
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
    // Scope the shortcut to the selected study. JupyterLab still owns the
    // normal single-cell execution, selection and keyboard focus.
    const runAndAdvance=()=>app.commands.execute('notebook:run-cell-and-select-next');
    const shortcutCommand='scpy-assistant:run-study-cell';
    const shortcut=app.commands.addCommand(shortcutCommand,{
      label:'Run study cell and select next',
      execute:()=>{
        const study=selected();
        const notebook=study && activeNotebook(study);
        if (!notebook || notebook!==shortcutNotebook || notebook.activeCell?.model.type!=='code' ||
            notebook.widgets.some(w=>w!==notebook.activeCell && notebook.isSelected(w))) return runAndAdvance();
        const cells=snapshot(notebook);
        const index=notebook.activeCellIndex;
        if (!needsScpCheck(cells,index)) return runAndAdvance();
        if (busy) {
          Notification.warning('Study busy. Cell not queued. Press Shift+Enter again when ready.',{autoClose:4500});
          return;
        }
        return run(()=>runNotebook(study,notebook,cells,[index],{shortcut:true}));
      }
    });
    const bindings=['editMode','commandMode'].map(mode=>app.commands.addKeyBinding({
      command:shortcutCommand,keys:['Shift Enter'],selector:'.jp-Notebook.jp-mod-'+mode+'[data-scpy-study]'
    }));
    panel.disposed.connect(()=>{
      bindStudyNotebook(null);
      bindings.forEach(binding=>binding.dispose());
      shortcut.dispose();
    });
    resetWorkflow.onclick=()=>run(async()=>{
      const study=selected();
      const state=activeGuides.forStudy(study.folder);
      const answer=await showDialog({title:'Reset workflow · '+study.title,
        body:'Remove all methods, links, progress and ignored suggestions. Automatic linking will pause until you turn it back on in Workflow tools. The notebook, files, Project and trials stay intact.',
        buttons:[Dialog.cancelButton(),Dialog.warnButton({label:'Reset workflow'})]});
      if (!answer.button.accept || selected()!==study) return;
      await persistence.flush(study.folder);
      const old={guides:state.guides,ignored:state.ignored,manualWorkflow:state.manualWorkflow,excludedCells:state.excludedCells};
      state.manualWorkflow=true;
      state.excludedCells=[];
      state.guides=[];
      state.ignored=[];
      activeGuides.changed(study.folder);
      try { await persistence.flush(study.folder); }
      catch (error) {
        Object.assign(state,old);
        activeGuides.changed(study.folder);
        throw error;
      }
      status.textContent='Workflow reset. The notebook and trials are unchanged.';
    });
    trashStudy.onclick=()=>run(async()=>{
      const study=selected();
      const documents=()=>[...app.shell.widgets('main')].flatMap(widget=>{
        const context=manager.contextForWidget(widget);
        return context?.path.startsWith(study.folder+'/') && !widget.isDisposed ? [context] : [];
      });
      const checkClean=()=>{
        if (documents().some(context=>context.model.dirty || context.sessionContext?.session?.kernel?.status==='busy'))
          throw Error('Finish running cells and save or close modified study files before deleting this study.');
      };
      checkClean();
      const body=new Widget({node:element('div','scpy-guide-dialog')});
      const field=element('label','scpy-study-field','Type the study name to confirm: '+study.title);
      const input=element('input','');
      input.setAttribute('aria-label','Study name to confirm');
      input.autocomplete='off';
      field.append(input);
      body.node.append(element('strong','',study.folder),
        element('p','','Close the study tabs and move the entire folder to the server’s Trash, including local data, notebook, notes, results and code history. External data stay in place. Close other sessions using this study first.'),field);
      const confirm=new Dialog({title:'Delete study?',body,
        buttons:[Dialog.cancelButton(),Dialog.warnButton({label:'Move to Trash'})],defaultButton:0});
      const submit=confirm.node.querySelector('.jp-mod-accept');
      submit.disabled=true;
      input.oninput=()=>{submit.disabled=input.value!==study.title;};
      const answer=await confirm.launch();
      if (!answer.button.accept || input.value!==study.title || selected()!==study) return;
      await persistence.flush(study.folder);
      const release=pauseClosing();
      try {
        checkClean();
        for (const path of new Set(documents().map(c=>c.path))) {
          checkClean();
          await manager.closeFile(path);
        }
        if (documents().length || selected()!==study) throw Error('Study tabs changed. Deletion cancelled.');
        await request('POST',{study:study.folder,study_id:study.study_id,confirm:input.value},
          settings.baseUrl.replace(/\/$/,'')+'/scpy-assistant/trash-study');
        persistence.entries.delete(study.folder);
        activeGuides.studies.delete(study.folder);
        projectViews.delete(study.folder);
        navigation.study=navigation.currentStudy=null;
        lastStudyMain=null;
        activeDocumentPath=null;
        await load();
        status.textContent=study.title+' moved to Trash.';
      } finally {release();}
    });
    refresh.addEventListener('click', () => run(async () => {
      await load();
      status.textContent = 'Study list refreshed. ' + summary;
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
      const item = selected();
      const path = await browseSource(item);
      if (!path || selected()!==item) return;
      const state = activeGuides.forStudy(item.folder);
      state.selectedDataset = {path};
      for (const block of state.guides) {
        if (block.id==='general-import' && block.target==='step-0' && importDrafts.has(block)) {
          importDrafts.get(block).path = path;
        }
      }
      activeGuides.changed(item.folder);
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
        body: new StudyForm(platform, path => request('POST', {path}, directoryEndpoint), async () => (await request()).default_data_dir, demo,
          () => request('GET',undefined,settings.baseUrl.replace(/\/$/,'')+'/scpy-assistant/gallery')),
        buttons: [Dialog.cancelButton(), Dialog.okButton({label: 'Create study'})], focusNodeSelector: 'input[name="title"]'});
      if (!result.button.accept) {status.textContent = summary; return;}
      status.textContent = result.value.gallery ? 'Downloading notebook…' : 'Creating your study...';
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
    // Desktop can create a gallery study while the same Lab session stays
    // open. Discover just the foreground notebook, preserving other drafts.
    let tabRevision = 0;
    const discoverStudy = async (widget,context,revision) => {
      const path = context.path;
      const current = () => revision===tabRevision && !widget.isDisposed &&
        app.shell.currentWidget===widget && context.path===path && !closingTabs && !panel.isDisposed;
      try {
        const item = await discoverNotebookStudy(context,current,
          () => request('GET',undefined,endpoint+'?data_dir=0'),
          folder => persistence.load(folder,activeGuides.forStudy(folder)));
        if (!item || !current()) return;
        if (!studyFor(widget)) {
          inventory.push(item);
          if (inventory.length===1) select.replaceChildren();
          select.appendChild(new Option(item.title,item.folder));
        }
        const target = studyFor(widget);
        if (target && target.study_id===item.study_id && target.folder!==navigation.study) await navigation.go(target);
      } catch (error) {
        if (current()) {status.textContent=error.message;status.dataset.error='true';}
      }
    };
    app.shell.currentChanged.connect((sender, change) => {
      const revision = ++tabRevision;
      const context = change.newValue && manager.contextForWidget(change.newValue);
      if (context) activeDocumentPath = context.path;
      if (restoring || closingTabs) return;
      const item = studyFor(change.newValue);
      if (item && item.folder !== navigation.study) void navigation.go(item);
      else {
        if (item) lastStudyMain = change.newValue;
        else if (/^studies\/[^/]+\/[^/]+\.ipynb$/.test(context?.path || '')) {
          void discoverStudy(change.newValue,context,revision);
        }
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
        if (!desktop) return;
        // Older Desktop versions only intercept navigation to the fixed Home URL.
        if (!window.dispatchEvent(new Event('scpy-assistant:home', {cancelable: true}))) return;
        window.location.assign(settings.baseUrl.replace(/\/$/, '') + '/scpy-assistant/desktop/home');
      },
    });
    palette.addItem({command: homeCommand, category: 'SpectroChemPy'});
    if (desktop) {
      app.commands.addCommand('scpy-assistant:review-workflow', {
        label:'Review proposed study workflow',
        execute:workflowReviewer({
          persistence,
          current:preview=>{
            const study=selected();
            if (busy || restoring || closingTabs || editing || dialog || !study ||
                study.folder!==preview.study || study.study_id!==preview.study_id ||
                study.notebook!==preview.notebook || !activeNotebook(study)) return null;
            return activeGuides.forStudy(study.folder);
          },
          confirm:async preview=>{
            const review=new Dialog({title:'Agent proposal · '+preview.study,
              body:new Widget({node:workflowReview(element,preview)}),defaultButton:0,
              buttons:[Dialog.cancelButton({label:'Dismiss'}),Dialog.okButton({label:'Apply workflow'})]});
            const expiry=setTimeout(()=>review.reject(),80000);
            try { return (await review.launch()).button.accept; }
            finally { clearTimeout(expiry); }
          },
          save:async apply=>{
            let result={status:'save_failed'};
            await run(async()=>{
              try { result=await apply(); }
              catch (error) {
                if (error.status===409) result={status:'revision_conflict'};
                throw error;
              }
              status.textContent=result.status==='applied' ? 'Workflow saved. Automatic linking is paused.' :
                'Workflow changed. Check your local edits before reloading.';
            });
            return result;
          }
        })
      });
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
    // Only a verified Home request starts this short wait. Rendering, switching
    // tabs and kernel restarts never schedule a run.
    if (desktop) window.scpyDesktopStudyOpened=async(widget,id,{mode,generation})=>{
      const ticket=++openingRequest;
      openingMode=mode;
      updateRestore();
      if (mode!=='auto' || !id || !generation) return;
      const context=widget.sessionContext;
      const visible=()=>ticket===openingRequest && !widget.isDisposed &&
        app.shell.currentWidget===widget && !document.hidden;
      let kernel=context.session?.kernel;
      for (let i=0;i<200 && visible();i++) {
        kernel??=context.session?.kernel;
        if (kernel && (kernel!==context.session?.kernel ||
            ['dead','restarting','autorestarting'].includes(kernel.status))) return;
        const study=selected();
        const notebook=widget.content;
        if (kernel?.status==='idle' && kernel.connectionStatus==='connected' &&
            study?.study_id===id && observedNotebook===notebook &&
            activeNotebook(study)===notebook && restoreRun.onclick &&
            !busy && !editing && !dialog && !restoring && !closingTabs) {
          const guard=freshSessionGuard(context,kernel);
          try {
            const state=await pythonSessionState(context,kernel);
            if (!visible() || context.session?.kernel!==kernel) return;
            if (state!=='fresh') {
              if (state==='used') status.textContent='Approved notebook not run automatically: this Python session already has recorded inputs. Use Clean run… to refresh it, or Run notebook… to review it.';
              else if (state==='not-python') status.textContent='Approved notebook not run automatically: the fresh session is not Python.';
              else status.textContent='Approved notebook not run automatically: the fresh Python session could not be verified.';
              return;
            }
            if (!guard.valid()) return;
            const valid=()=>visible() && guard.valid();
            const live=snapshot(notebook);
            return await run(()=>runNotebook(study,notebook,live,runRange(live),{opening:{generation,valid}}));
          } finally { guard.dispose(); }
        }
        await new Promise(resolve=>setTimeout(resolve,100));
      }
    };
    app.commands.addCommand('scpy-assistant:ready', {label: 'Wait for Assistant study restoration', execute: () => initialization});
    render();
  }
};
