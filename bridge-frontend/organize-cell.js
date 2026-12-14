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

export function applyOrganization(notebook,index,cells,guides) {
  const model=notebook.model;
  const shared=model.sharedModel;
  const ids=cells.filter(c=>c.cell_type==='code').map(c=>c.id);
  if (model.cells.get(index)?.id!==ids[0]) throw Error('The cell moved. Review it again.');
  const updates=[];
  for (const block of guides) for (const [key,links] of Object.entries(block.cell_links || {})) {
    if (!links.includes(ids[0])) continue;
    const updated=links.flatMap(id=>id===ids[0]?ids:[id]);
    if (updated.length>32) throw Error('Too many linked cells. Choose fewer splits or create a copy.');
    updates.push({block,key,updated});
  }
  shared.transact(()=>{
    shared.deleteCellRange(index,index+1);
    shared.insertCells(index,cells);
  });
  for (const {block,key,updated} of updates) block.cell_links[key]=updated;
  notebook.activeCellIndex=index+cells.findIndex(c=>c.cell_type==='code');
  return updates.length;
}

export function organizationPreview(element,source,sections) {
  const node=element('div','scpy-notebook-preview scpy-organize');
  const label=element('label','scpy-preview-heading');
  const includeText=element('input','');
  includeText.type='checkbox';
  includeText.checked=true;
  label.append(includeText,' Add Markdown text');
  const count=element('strong','');
  const list=element('div','scpy-preview-list');
  const rows=[];
  const lines=source.split('\n');
  function refresh() {
    const groups=sections.filter(s=>s.split);
    count.textContent=groups.length+' code cells · '+(includeText.checked?groups.filter(s=>s.title.trim()).length:0)+' Markdown cells';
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
  node.append(element('p','','Check a line to start a new cell. Uncheck it to join the previous cell. Edit the text below each split.'),
    label,count,list,element('p','','No code runs. Split cells lose previous outputs and execution counts. Rerun to check results. Apply extends existing step links to all parts. A copy is a separate notebook in the study folder.'));
  refresh();
  return {node,parts:()=>organizeParts(source,sections,includeText.checked)};
}
