// Notebook metadata can lag a kernel switch. Recheck both before writing.
export function pythonNotebook(model,language) {
  const hints=[model.getMetadata('language_info')?.name,model.getMetadata('kernelspec')?.language,language];
  return hints.every(value=>!value || /^python(?:[23])?$/i.test(value));
}

export async function checkPython(widget) {
  const session=widget.context.sessionContext;
  const kernel=session?.session?.kernel;
  const language=(await kernel?.info)?.language_info?.name;
  if (session?.session?.kernel!==kernel || !pythonNotebook(widget.content.model,language))
    throw Error('Organize cell requires a Python notebook. Check the kernel and try again.');
}

// The server supplies syntax boundaries only. Slice the live source locally.
export function organizeParts(source,sections,includeText) {
  const starts=sections.filter(s=>s.split);
  const lines=source.split('\n');
  if (starts.length<2 || starts[0].start!==1) throw Error('Choose at least one split.');
  return starts.map(({start,title},i)=>{
    const end=starts[i+1]?.start-1 || lines.length;
    if (!Number.isInteger(start) || start<1 || start>end || end>lines.length)
      throw Error('Invalid split. Review this cell again.');
    return {source:lines.slice(start-1,end).join('\n'),title:includeText?title.trim():'',start,end};
  });
}

export function organizedCells(original,parts) {
  if (parts.map(p=>p.source).join('\n')!==original.source) throw Error('The cell changed. Review it again.');
  return parts.flatMap(({source,title},i)=>{
    const cells=[];
    if (title) cells.push({id:crypto.randomUUID(),cell_type:'markdown',metadata:{},source:title});
    const metadata=i?{}:structuredClone(original.metadata);
    delete metadata.execution;
    delete metadata.trusted;
    cells.push({id:i?crypto.randomUUID():original.id,cell_type:'code',metadata,source,outputs:[],execution_count:null});
    return cells;
  });
}

export function excludeCells(state,ids) {
  const excluded=[...new Set([...(state.excludedCells || []),...ids])];
  if (excluded.length>256) state.manualWorkflow=true;
  else state.excludedCells=excluded;
}

export function applyOrganizations(notebook,changes,guides,state) {
  const {model}=notebook;
  const shared=model.sharedModel;
  const replacements=new Map();
  const ordered=[...changes].sort((a,b)=>b.index-a.index);
  if (!ordered.length) throw Error('Choose a cell to split.');
  for (const {index,cells} of ordered) {
    const ids=cells.filter(c=>c.cell_type==='code').map(c=>c.id);
    if (!ids[0] || replacements.has(ids[0]) || model.cells.get(index)?.id!==ids[0])
      throw Error('The cell moved. Review it again.');
    replacements.set(ids[0],ids);
  }
  const updates=[];
  for (const block of guides) for (const [key,links] of Object.entries(block.cell_links || {})) {
    if (!links.some(id=>replacements.has(id))) continue;
    const updated=links.flatMap(id=>replacements.get(id) || [id]);
    if (updated.length>32) throw Error('Too many linked cells. Choose fewer splits or export the notebook.');
    updates.push({block,key,updated});
  }
  shared.transact(()=>{
    for (const {index,cells} of ordered) {
      shared.deleteCellRange(index,index+1);
      shared.insertCells(index,cells);
    }
  });
  // Auto-adding a method after a split would invalidate the backup's
  // method signatures. Pause even for queued analysis of unrelated cells.
  if (state) state.manualWorkflow=true;
  for (const {block,key,updated} of updates) block.cell_links[key]=updated;
  const {index,cells}=ordered.at(-1);
  notebook.activeCellIndex=index+cells.findIndex(c=>c.cell_type==='code');
  return updates.length;
}

const notice='No code runs. Split cells lose previous outputs and execution counts. Rerun to check results. Apply saves all current cells, including unsaved edits and outputs, in history/ and extends step links. Automatic linking pauses to protect restoration. Resume in Workflow tools. Export leaves the study unchanged.';

export function organizationPreview(element,source,sections,bulk=null) {
  const node=element('div','scpy-notebook-preview scpy-organize');
  const label=element('label','scpy-preview-heading');
  const includeText=element('input','');
  includeText.type='checkbox';
  includeText.checked=bulk?.text.checked ?? true;
  label.append(includeText,' Add Markdown text');
  const count=element('strong','');
  const list=element('div','scpy-preview-list');
  const rows=[];
  const lines=source.split('\n');
  function refresh() {
    const groups=sections.filter(s=>s.split);
    count.textContent=groups.length+' code cells · '+(includeText.checked?groups.filter(s=>s.title.trim()).length:0)+' Markdown cells';
    bulk?.changed();
    rows.forEach(({part,input},i)=>{
      part.classList.toggle('scpy-preview-proposal',sections[i].split);
      input.hidden=!includeText.checked || !sections[i].split;
    });
  }
  includeText.onchange=refresh;
  sections.forEach((s,i)=>{
    const part=element('section','');
    const end=sections[i+1]?.start-1 || lines.length;
    const row=element('label','scpy-preview-heading');
    const toggle=element('input','');
    toggle.type='checkbox';
    toggle.checked=s.split;
    toggle.disabled=!i;
    toggle.onchange=()=>{s.split=toggle.checked;refresh();};
    row.append(toggle,(i?'Start new cell':'First cell')+' · L'+s.start+(end===s.start?'':'–'+end));
    const input=element('input','scpy-organize-heading');
    input.type='text';
    input.setAttribute('aria-label','Markdown text at line '+s.start);
    input.value=s.title;
    input.maxLength=160;
    input.oninput=()=>{s.title=input.value;refresh();};
    part.append(row,input,element('pre','',lines.slice(s.start-1,end).join('\n')));
    list.append(part);
    rows.push({part,input});
  });
  if (bulk) {
    refresh();
    return {node:list,setText:value=>{includeText.checked=value;refresh();}};
  }
  node.append(element('p','','Check a line to start a new cell. Uncheck it to join the previous cell. Edit the text below each split.'),
    label,count,list,element('p','',notice));
  refresh();
  return {node,parts:()=>organizeParts(source,sections,includeText.checked)};
}

export function notebookPreview(element,entries) {
  const node=element('div','scpy-notebook-preview scpy-organize');
  const label=element('label','scpy-preview-heading');
  const text=element('input','');
  text.type='checkbox';
  text.checked=true;
  label.append(text,' Add Markdown text');
  const list=element('div','scpy-preview-list scpy-organize-all');
  const count=element('strong','');
  const selected=()=>entries.filter(e=>e.selected && e.sections.filter(s=>s.split).length>1);
  let updating=true;
  const refresh=()=>{
    if (updating) return;
    const choices=selected();
    const parts=choices.flatMap(e=>e.sections.filter(s=>s.split));
    count.textContent=choices.length+' selected → '+parts.length+' code cells · '+
      (text.checked?parts.filter(s=>s.title.trim()).length:0)+' Markdown cells';
  };
  for (const entry of entries) {
    const {source,sections,label}=entry;
    if (!sections) {
      list.append(element('p','scpy-assistant-muted',label+' · Unchanged · '+entry.reason));
      continue;
    }
    const row=element('div','scpy-organize-row');
    const select=element('input','');
    select.type='checkbox';
    select.setAttribute('aria-label','Split '+label);
    const lines=source.trim().split('\n').length;
    entry.selected=select.checked=lines>=8;
    const details=element('details','');
    const summary=element('summary','');
    const changed=()=>{
      const n=sections.filter(s=>s.split).length;
      summary.textContent=label+' · '+lines+' lines → '+(n>1?n+' cells':'unchanged');
      refresh();
    };
    details.append(summary,element('pre','',source.trim().split('\n')[0].slice(0,100)));
    details.ontoggle=()=>{
      if (!details.open || entry.editor) return;
      entry.editor=organizationPreview(element,source,sections,{text,changed});
      details.append(entry.editor.node);
    };
    select.onchange=()=>{entry.selected=select.checked;refresh();};
    row.append(select,details);
    list.append(row);
    changed();
  }
  updating=false;
  text.onchange=()=>{
    updating=true;
    for (const e of entries) e.editor?.setText(text.checked);
    updating=false;
    refresh();
  };
  refresh();
  node.append(element('p','','Select cells to split. Expand a row to edit breaks and text. Cells with 8 or more lines are preselected. Existing Markdown stays in place.'),
    label,count,list,element('p','',notice));
  return {node,changes:()=>selected().map(e=>({index:e.index,
    cells:organizedCells(e.original,organizeParts(e.source,e.sections,text.checked))}))};
}

export function protectedLayout(content) {
  return content.cells.some(c=>c.metadata?.editable===false || c.metadata?.deletable===false);
}

// Older formats omit IDs on disk. Keep live IDs in the private backup.
export function layoutContent(model) {
  const content=model.toJSON();
  if (content.cells.length!==model.cells.length) throw Error('Notebook changed. Review it again.');
  content.cells.forEach((cell,index)=>{cell.id=model.cells.get(index).id;});
  return content;
}

export function layoutLinks(guides) {
  return guides.map(g=>({id:g.id,instance:g.instance || null,steps:g.steps.map(s=>s.text),
    links:structuredClone(g.cell_links || {})}));
}

export function prepareLayout(version,guides) {
  const {content,links}=version;
  const cells=content?.cells;
  if (content?.nbformat!==4 || !Array.isArray(cells) || !cells.length ||
      new Set(cells.map(c=>c.id)).size!==cells.length ||
      cells.some(c=>typeof c.id!=='string' || !/^[\w-]{1,64}$/.test(c.id) ||
        !['code','markdown','raw'].includes(c.cell_type) || typeof c.source!=='string' ||
        !c.metadata || typeof c.metadata!=='object' || Array.isArray(c.metadata) ||
        (c.cell_type==='code' && !Array.isArray(c.outputs))))
    throw Error('Invalid saved cells. Notebook unchanged.');
  const current=layoutLinks(guides);
  if (!Array.isArray(links) || links.length!==current.length || current.some((g,i)=>
    g.id!==links[i]?.id || g.instance!==links[i].instance ||
    JSON.stringify(g.steps)!==JSON.stringify(links[i].steps)))
    throw Error('Workflow steps changed. Restore requires the same methods and steps.');
  for (const g of links) {
    if (!g.links || typeof g.links!=='object' || Array.isArray(g.links) ||
        Object.entries(g.links).some(([key,ids])=>!/^[-\w]+$/.test(key) ||
          !Array.isArray(ids) || ids.length>32 || ids.some(id=>typeof id!=='string')))
      throw Error('Invalid saved workflow links.');
  }
  for (const cell of cells) delete cell.metadata.trusted;
  return {cells,links};
}
