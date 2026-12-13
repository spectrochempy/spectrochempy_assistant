import {snapshot} from './workflow-preview.js';

// Each code cell has one slot even when several steps share it.
// Text, unlinked cells and disabled steps must not be moved implicitly.
export function cellOrder(cells,choices,links) {
  const order=[];
  const positions=new Map(cells.map((cell,i)=>[cell.id,i]));
  if (positions.size!==cells.length || cells.some(cell=>!cell.id)) return null;
  for (const [key] of choices) {
    const indices=(links[key] || []).map(id=>positions.get(id));
    if (indices.includes(undefined)) return null;
    for (const i of indices.sort((a,b)=>a-b)) {
      if (cells[i].type==='code' && !order.includes(i)) order.push(i);
    }
  }
  const slots=[...order].sort((a,b)=>a-b);
  return slots.flatMap((to,i)=>to===order[i]?[]:[{from:order[i],to}]);
}

export function applyCellOrder(widget,study,cells,moves) {
  const notebook=widget.content, model=notebook.model;
  if (widget.isDisposed || widget.context.path!==study.notebook || widget.context.model!==model ||
      model.readOnly || widget.context.contentsModel?.writable===false ||
      JSON.stringify(snapshot(notebook))!==JSON.stringify(cells)) throw Error('Notebook changed or read-only. Review again.');
  const shared=model.sharedModel;
  const active=notebook.activeCell?.model?.id;
  const changes=moves.map(({from,to})=>{
    const cell=model.cells.get(from);
    if (cell.type!=='code' || cell.executionState==='running' ||
        cell.getMetadata('editable')===false || cell.getMetadata('deletable')===false)
      throw Error('Wait for execution to finish and check cell permissions.');
    return {to,value:cell.sharedModel.toJSON(),dirty:cell.isDirty};
  });
  // One undoable change. Read all inputs before changing any positions.
  shared.transact(()=>{
    for (const {to} of [...changes].reverse()) shared.deleteCellRange(to,to+1);
    for (const {to,value} of changes) shared.insertCell(to,value);
  });
  for (const {to,dirty} of changes) model.cells.get(to).isDirty=dirty;
  const next=changes.find(({value})=>value.id===active);
  if (next) notebook.activeCellIndex=next.to;
}

// A shared cell cannot occupy two slots. Split only a standalone reader
// followed by a numeric mask and optional rich display of the same dataset.
export function sharedOrder(cells,choices,links) {
  const positions=new Map(cells.map((cell,i)=>[cell.id,i]));
  const steps=choices.map(([key,step])=>({key,label:step.label,indices:(links[key]||[])
    .map(id=>positions.get(id)).filter(i=>cells[i]?.type==='code')}));
  const seen=new Map();
  for (const [j,step] of steps.entries()) {
    for (const index of step.indices) {
      const first=seen.get(index);
      seen.set(index,j);
      if (first===undefined || j===first+1) continue;
      const middle=steps.slice(first+1,j);
      if (!middle.some(s=>s.indices.some(i=>i!==index))) continue;
      const blocked={reason:'These steps share a code cell. Split it in the notebook and relink the steps before moving them apart.'};
      const source=cells[index].source.trimEnd();
      const lines=source.split('\n');
      const read=/^([A-Za-z_]\w*)\s*=\s*scp\.(?:read(?:_\w+)?|load|\w+\.read)\(\s*(?:"[^"\\]*"|'[^'\\]*'|\w+)\s*\)\s*(?:\[[\d,:+. -]+\])?\s*$/.exec(lines[0]);
      const mask=/^(\w+)\[[\d,:+. -]+\]\s*=\s*scp\.MASKED\s*$/.exec(lines[1]||'');
      if (!read || read[1]!==mask?.[1] || lines.length>3 ||
          (lines.length===3 && lines[2].trim()!==read[1]) ||
          steps[first].indices.length!==1 || step.indices.length!==1 ||
          !steps[first].label.startsWith('Read '+read[1]+' ·') || !step.label.startsWith('Mask '+read[1]+'[') ||
          Object.values(links).filter(ids=>ids.includes(cells[index].id)).length!==2) return blocked;
      const plots=[];
      for (const [n,s] of middle.entries()) {
        const pos=s.indices[0];
        const call=/^(?:_\s*=\s*)?(\w+)\.plot\w*\([^\n;]*\)$/.exec(cells[pos]?.source.trim() || '');
        if (s.indices.length!==1 || pos!==index+n+1 || call?.[1]!==read[1]) return blocked;
        plots.push(cells[pos].source);
      }
      return {index,readKey:steps[first].key,read:lines[0],plots,mask:lines.slice(1).join('\n')};
    }
  }
  return null;
}

export function splitForPlots(widget,study,cells,block,plan) {
  const {index,readKey,plots,read,mask}=plan;
  const {content:notebook,context}=widget;
  const model=notebook.model;
  if (widget.isDisposed || context.path!==study.notebook || context.model!==model ||
      model.readOnly || context.contentsModel?.writable===false ||
      JSON.stringify(snapshot(notebook))!==JSON.stringify(cells)) throw Error('Notebook changed or read-only. Review again.');
  const original=model.cells.get(index);
  const oldId=original.id;
  const ids=block.cell_links[readKey];
  if (!ids.includes(oldId) || original.getMetadata('editable')===false ||
      original.getMetadata('deletable')===false || context.sessionContext?.session?.kernel?.status==='busy' ||
      plots.concat(mask).some((_,n)=>model.cells.get(index+n).executionState==='running'))
    throw Error('Check cell links and permissions and wait for execution to finish.');
  // The original cell ID, metadata and previous display stay with the mask.
  const value=original.sharedModel.toJSON();
  const shared=model.sharedModel;
  const id=globalThis.crypto.randomUUID();
  shared.transact(()=>{
    shared.deleteCellRange(index,index+1);
    shared.insertCell(index,{id,cell_type:'code',source:read,metadata:{},outputs:[],execution_count:null});
    shared.insertCell(index+plots.length+1,{...value,source:mask});
  });
  block.cell_links[readKey]=ids.map(key=>key===oldId?id:key);
  model.cells.get(index+plots.length+1).isDirty=true;
  notebook.activeCellIndex=index;
}
