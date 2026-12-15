// Read live kernel summaries without assigning variables or adding notebook cells.
export const DATASET_EXPRESSION = `__import__('IPython.display', fromlist=['JSON']).JSON({'objects': [{'name': name, 'identity': str(id(value)), 'shape': list(value.shape), 'dims': list(value.dims), 'units': str(value.units), 'axis_units': str(getattr(getattr(value, 'x', None), 'units', None)), 'filename': str(getattr(value, 'meta', {}).get('pathname') or getattr(value, 'filename', '') or '')} for name, value in list(globals().items()) if not name.startswith('_') and type(value).__name__ == 'NDDataset']})`;

// Resolve both sides in the kernel: this also handles study links to external data.
export function datasetExpression(source) {
  if (!source) return DATASET_EXPRESSION;
  const path = JSON.stringify(source);
  return `(__import__('IPython.display', fromlist=['JSON']).JSON((lambda payload, source: dict(payload, matches=[item['name'] for item in payload['objects'] if item['filename'] and (lambda origin: origin == source or (source.is_dir() and source in origin.parents) or (source.name in ('fid', 'ser') and origin == source.parent))(__import__('pathlib').Path(item['filename']).resolve())]))((${DATASET_EXPRESSION}).data, __import__('pathlib').Path(${path}).resolve())))`;
}

// A manual choice is valid only for this source and this exact live object.
export async function resolveDataset(state, kernel, source) {
  if (kernel.status !== 'idle') {
    state.datasetVariable = null;
    state.datasetChoice = null;
    state.datasetCandidates = [];
    state.datasetCandidateSource = source;
    return;
  }
  const candidates = kernel.objects.filter(item => (kernel.matches || []).includes(item.name));
  state.datasetCandidates = candidates.map(item => item.name);
  state.datasetCandidateSource = source;
  const prior = state.datasetChoice;
  const existing = candidates.find(item => item.name === prior?.name && item.identity === prior?.identity);
  let choice = prior?.source === source && prior?.kernel === kernel.id && existing ? existing : null;
  if (!choice && candidates.length === 1) choice = candidates[0];
  // Context collection must not open a dialog or choose arbitrarily among matches.
  state.datasetVariable = choice?.name || null;
  state.datasetChoice = choice ? {source, kernel:kernel.id, name:choice.name, identity:choice.identity} : null;
}

export async function inspectDatasets(widget, source = null, project = null) {
  const kernel = widget?.sessionContext?.session?.kernel;
  if (!kernel) return {id:null, status:'not_connected', objects:[]};
  const id = kernel.id;
  if (kernel.status !== 'idle') return {id, status:kernel.status, objects:[]};
  const expressions = {scpy_context:datasetExpression(source)};
  if (project) {
    const payload = JSON.stringify(JSON.stringify(project));
    expressions.scpy_diagnostics = "__import__('IPython.display', fromlist=['JSON']).JSON(" +
      "__import__('scpy_installer_save_bridge.trial_diagnostics', fromlist=['diagnostic_candidates']).diagnostic_candidates(get_ipython().user_ns))";
    expressions.scpy_assignment = "__import__('IPython.display', fromlist=['JSON']).JSON(" +
      "__import__('scpy_installer_save_bridge.study_project', fromlist=['assignment_evidence']).assignment_evidence(" +
      `get_ipython(), __import__('json').loads(${payload})))`;
  }
  const reply = await kernel.requestExecute({code:'', silent:true, store_history:false,
    user_expressions:expressions}).done;
  // execute_reply can arrive just before the matching IOPub idle notification.
  if (kernel.status === 'busy' && kernel.statusChanged) await new Promise(resolve => {
    const finish = () => {clearTimeout(timer); kernel.statusChanged.disconnect(changed); resolve();};
    const changed = () => {if (kernel.status !== 'busy') finish();};
    const timer = setTimeout(finish, 1000);
    kernel.statusChanged.connect(changed);
    changed();
  });
  if (widget.sessionContext.session?.kernel?.id !== id) throw new Error('The kernel changed during inspection. Retry your request.');
  const result = reply.content.user_expressions?.scpy_context;
  if (result?.status !== 'ok' || !result.data?.['application/json']) throw new Error('Could not inspect live kernel datasets.');
  const evidence = reply.content.user_expressions?.scpy_assignment?.data?.['application/json'];
  const diagnostics = reply.content.user_expressions?.scpy_diagnostics?.data?.['application/json'];
  const extra = project ? {assignment:evidence?.paths, origins:evidence?.origins,
    diagnostics:Array.isArray(diagnostics) ? diagnostics : []} : {};
  return {id, status:'idle', ...extra, objects:result.data['application/json'].objects, matches:result.data['application/json'].matches || []};
}

export const blockKey = guide => guide.instance || guide.id;

export function workflowChoices(block, source, targets) {
  const named = Object.entries(targets).filter(([,target]) => target.guide === block.id);
  const original = source?.steps.length === block.steps.length &&
    block.steps.every((step,i) => step.enabled && step.text === source.steps[i]);
  const numbered = block.target?.startsWith('step-') ||
    [block.progress,block.cell_links].some(map => Object.keys(map || {}).some(key => key.startsWith('step-')));
  if (original && named.length && !numbered) return {original, choices:named};

  const choices = block.steps.flatMap((step,i) => step.enabled ? [[`step-${i}`, {label:step.text}]] : []);
  // NMR shortcuts are independent of the editable instructions. Keep each
  // marked shortcut reachable until the researcher clears its status.
  for (const [key, target] of named) {
    if (key === block.target || block.progress?.[key] || block.cell_links?.[key]) choices.push([key,target]);
  }
  return {original,choices};
}

// Only enabled steps and visible named shortcuts can receive notebook focus.
export function linkedSteps(guides,inventory,targets,id) {
  return guides.flatMap((block,index)=>{
    const source=inventory.find(item=>item.id===block.id);
    return workflowChoices(block,source,targets).choices
      .filter(([key])=>block.cell_links?.[key]?.includes(id))
      .map(([key,step])=>({block,index,key,step}));
  });
}

// A numbered focus refers to an editable step. Follow the same object on reorder.
export function editSteps(guide, edit) {
  const index = guide.target?.match(/^step-(\d+)$/)?.[1];
  const focused = index === undefined ? null : guide.steps[Number(index)];
  // Editing resets completion. Explicit bookmarks follow the step until removal.
  const before = guide.steps.map(step => ({step, text:step.text}));
  edit(guide.steps);
  for (const {step,text} of before) if (step.text!==text) delete step.generated_fit;
  for (const map of ['progress','cell_links']) {
    if (!guide[map]) continue;
    const updated = {};
    for (const [key,mark] of Object.entries(guide[map])) {
      if (!key.startsWith('step-')) { updated[key] = mark; continue; }
      const old = before[Number(key.slice(5))];
      const next = guide.steps.indexOf(old?.step);
      if (next >= 0 && (map === 'cell_links' || old.step.text === old.text)) updated[`step-${next}`] = mark;
    }
    guide[map] = updated;
  }
  if (!focused) return;
  if (focused.enabled && guide.steps.includes(focused)) guide.target = `step-${guide.steps.indexOf(focused)}`;
  else delete guide.target;
}

export class ActiveGuides {
  constructor(onChange = () => {}) {this.studies = new Map();this.onChange=onChange;}
  changed(study) {this.onChange(study,this.forStudy(study));}
  forStudy(study) {
    if (!this.studies.has(study)) this.studies.set(study, {guides:[], datasetVariable:null});
    return this.studies.get(study);
  }
  // No persistence or live workflow changes until the dialog is accepted.
  editMethod(study, block) {
    const state = this.forStudy(study);
    const original = JSON.stringify(state.guides);
    const index = state.guides.indexOf(block);
    const draft = {
      guide: structuredClone(block), position: index, remove: false,
      apply: () => {
        const {guides} = this.forStudy(study);
        if (index < 0 || guides[index] !== block || JSON.stringify(guides) !== original) return false;
        if (!draft.remove && draft.position === index && JSON.stringify(draft.guide) === JSON.stringify(block)) return true;
        guides.splice(index, 1);
        if (!draft.remove) {
          // Import controls keep unsaved settings keyed by the live block.
          for (const key of Object.keys(block)) {
            if (!Object.hasOwn(draft.guide, key)) delete block[key];
          }
          Object.assign(block, draft.guide);
          guides.splice(draft.position, 0, block);
        }
        this.changed(study);
        return true;
      }
    };
    return draft;
  }
  append(study, guide) {
    const guides = this.forStudy(study).guides;
    if (guides.length >= 8) throw new Error('Choose at most eight methods.');
    const block = {id:guide.id, title:guide.title, steps:guide.steps.map(text => ({text, enabled:true}))};
    // Re-adding even the first method must not inherit a removed method's trials.
    block.instance = globalThis.crypto.randomUUID();
    guides.push(block);
    this.changed(study);
    return block;
  }
  add(study, guide, target) {
    const active = this.forStudy(study).guides.find(item => item.id === guide.id) || this.append(study, guide);
    if (target) this.focus(study, active, target);
  }
  focus(study, block, target) {
    const guides = this.forStudy(study).guides;
    if (!guides.includes(block) || block.target === target) return;
    for (const item of guides) delete item.target;
    block.target = target;
    this.changed(study);
  }
  clearTarget(study) {
    const active = this.forStudy(study).guides.find(item => item.target);
    if (!active) return;
    delete active.target;
    this.changed(study);
  }
  remove(study, id) {const state = this.forStudy(study); state.guides = state.guides.filter(guide => blockKey(guide) !== id);this.changed(study);}
  move(study, id, offset) {
    const guides = this.forStudy(study).guides;
    const index = guides.findIndex(guide => blockKey(guide) === id), target = index + offset;
    if (index >= 0 && target >= 0 && target < guides.length) {[guides[index],guides[target]] = [guides[target],guides[index]];this.changed(study);}
  }
}

// Persist the desired plan and source, never kernel objects, identities or outputs.
export function contextSnapshot(state) {
  return {guides:state.guides.map(({id,title,instance,steps,target,progress,cell_links})=>({id,
    ...(id==='custom' && title ? {title} : {}),
    ...(cell_links && Object.keys(cell_links).length ? {cell_links:structuredClone(cell_links)} : {}),
    ...(progress && Object.keys(progress).length ? {progress:{...progress}} : {}),...(instance ? {instance} : {}),...(target ? {target} : {}),
    steps:steps.map(({text,enabled,generated_fit})=>({text,enabled,...(generated_fit===true?{generated_fit:true}:{})}))})),
    ...(state.manualWorkflow ? {manual_workflow:true} : {}),
    ...(state.excludedCells?.length ? {excluded_cells:[...state.excludedCells]} : {}),
    ...(state.ignored?.length ? {ignored_suggestions:[...state.ignored]} : {}),
    selected_dataset:state.selectedDataset || null};
}

export class StudyContextPersistence {
  constructor(read, write, notify = () => {}) {
    this.read=read; this.write=write; this.notify=notify;
    this.writer=globalThis.crypto.randomUUID(); this.entries=new Map();
  }
  async load(study, state) {
    // Switching away and back can start a second discovery before the first
    // context request completes. Both callers need the same restored state.
    if(this.entries.has(study))return this.entries.get(study).loading;
    const entry={revision:0,sequence:0,dirty:false,loaded:false,message:'Loading saved context…'};
    this.entries.set(study,entry);
    entry.loading = this.restore(study,state,entry);
    return entry.loading;
  }
  async restore(study,state,entry) {
    try {
      const saved=await this.read(study);
      state.manualWorkflow=!!saved.manual_workflow;
      state.excludedCells=saved.excluded_cells || [];
      state.ignored=saved.ignored_suggestions || [];
      state.guides=saved.guides;
      state.selectedDataset=saved.selected_dataset;
      state.datasetVariable=null; state.datasetChoice=null; state.datasetCandidates=[];
      entry.revision=saved.revision;entry.loaded=true;entry.message='Context saved with this study.';
    } catch(error) {entry.error=error;entry.message=`Context could not be restored: ${error.message}`;}
    this.notify(study,entry);
  }
  changed(study, state) {
    const entry=this.entries.get(study);
    if(!entry?.loaded)return;
    entry.value=contextSnapshot(state);entry.sequence++;entry.dirty=true;
    entry.message='Saving context…';this.notify(study,entry);
    clearTimeout(entry.timer);
    entry.timer=setTimeout(()=>{this.flush(study).catch(()=>{});},150);
  }
  canOrganize(study) {
    const entry=this.entries.get(study);
    return !!entry?.loaded && !entry.error;
  }
  async verifyLayoutContext(study) {
    await this.flush(study);
    const saved=await this.read(study);
    const entry=this.entries.get(study);
    if (!this.canOrganize(study) || entry.dirty || saved.revision!==entry.revision)
      throw Error('Study context changed. Reload the study before organizing cells.');
  }
  async flush(study) {
    const entry=this.entries.get(study);
    if(!entry?.loaded)throw entry?.error || Error('Study context has not loaded yet.');
    clearTimeout(entry.timer);
    if(!entry.dirty)return;
    if(entry.pendingSequence===entry.sequence)return entry.pending;
    const sequence=entry.sequence;
    entry.pendingSequence=sequence;
    entry.pending=this.write(study,{...entry.value,revision:entry.revision,writer:this.writer,sequence})
      .then(saved=>{
        entry.revision=Math.max(entry.revision,saved.revision);
        if(sequence===entry.sequence){entry.dirty=false;entry.error=null;entry.message='Context saved with this study.';}
        this.notify(study,entry);
      }).catch(error=>{
        if(sequence===entry.sequence){entry.error=error;entry.message=`Context not saved: ${error.message}`;this.notify(study,entry);}
        throw error;
      }).finally(()=>{if(sequence===entry.pendingSequence)entry.pendingSequence=null;});
    return entry.pending;
  }
  flushAll() {return Promise.all([...this.entries.keys()].map(study=>this.flush(study).catch(()=>{})));}
}
