import {importLabels} from './import-cells.js';
import {readHint,readHints} from './read-hints.js';
import {linkCell,suggestSteps} from './workflow-cells.js';

export function snapshot(notebook) {
  const cells = notebook.model.cells;
  return Array.from({length:cells.length},(_,index)=>{
    const cell = cells.get(index);
    return {id:cell.id,type:cell.type,source:cell.sharedModel.getSource()};
  });
}

// Conservative local matches. Unlinked code is evidence for review only.
// A read followed by its rich display can cover two steps in one cell.
function covers(cell,step,name) {
  if (cell.type!=='code' || cell.source.length>50000 || /"""|'''|^\s*%%/m.test(cell.source)) return false;
  const lines=cell.source.split('\n').map(line=>line.trim()).filter(line=>line && !line.startsWith('#'));
  if (step===1) return lines.at(-1)===name;
  if (step===2) return lines.some(line=>line.match(/^(?:\w+\s*=\s*)?(\w+)\.plot(?:_\w+)?\s*\(/)?.[1]===name);
  if (step===3) return lines.some(line=>{
    const expression=line.replace(/^\w+\s*=\s*/,'');
    return expression.match(/^scp\.write\(\s*(\w+)(?:\.copy\(\))?\s*,/)?.[1]===name ||
      expression.match(/^(\w+)(?:\.copy\(\))?\.(?:save|save_as|write|dump)\(/)?.[1]===name;
  });
  return false;
}

export async function planWorkflow(notebook,methods,source,generate) {
  const cells=snapshot(notebook);
  const reads=readHints(notebook);
  const rows=[];
  const imports=methods.filter(m=>m.block.id==='general-import');
  for (const {block,choices,original,draft={},title} of methods) {
    const hint=readHint(reads,block);
    const variable=(draft.variable ?? hint?.variable ?? source.variable ?? 'X').trim();
    const path=(draft.path ?? source.path ?? '').trim();
    const ambiguous=!hint && (reads.length>1 || imports.length>1);
    const matches=cells.map((cell,index)=>({cell,index}));
    for (const [key,step] of choices) {
      const i=Number(key.slice(5));
      const recipe=original && block.id==='general-import' && key==='step-'+i && importLabels[i];
      const label=recipe || title+' · '+step.label;
      const linked=block.cell_links?.[key] || [];
      let existing=matches.filter(({cell})=>linked.includes(cell.id));
      if (!existing.length && recipe && !ambiguous) {
        existing=matches.filter(({cell})=>i===0 ? cell.id===hint?.id : covers(cell,i,variable));
      } else if (!existing.length && !recipe && original && methods.filter(m=>m.block.id===block.id).length===1) {
        existing=matches.filter(({cell})=>suggestSteps({type:cell.type,sharedModel:{getSource:()=>cell.source}})
          .some(call=>call.guide===block.id && call.target===key));
      }
      const row={block,key,label,existing,markdown:'### '+(recipe || title)+'\n\n'+step.label};
      rows.push(row);
      if (existing.length) continue;
      if (block.progress?.[key]) row.reason=block.progress[key]==='done'?'Marked done':'Skipped';
      else if (linked.length) row.reason='Missing linked cell · review the link first';
      else if (!recipe) row.manual=true;
      else if (ambiguous) row.reason='Link the intended read cell first';
      else if (i===0 && !path) {
        row.reason='Choose a file in Read data to complete this example.';
        row.code=variable+' = scp.read("<file>")';
      }
      else row.values={recipe:key,variable,...(i===0?{path,reader:draft.reader || 'auto',
        source:/^(?:[A-Za-z]:[\\/]|[\\/]|~[\\/])/.test(path)?'server':'browser'}:{}),
        ...(i===3?{filename:(draft.filename ?? variable+'.scp').trim()}:{})};
    }
  }
  await Promise.all(rows.filter(r=>r.values).map(async row=>{
    try {
      row.code=await generate(row.values);
      if (row.key==='step-0') {
        // Inspection is its own cell. Avoid repeating a preceding SCP import.
        const end='\n'+row.values.variable;
        if (row.code.endsWith(end)) row.code=row.code.slice(0,-end.length);
      }
    } catch (error) {row.reason=error.message;}
  }));
  // Insert before a later known step, otherwise after the preceding step.
  // Never move, rewrite or infer links on existing notebook cells.
  let previous=-1;
  for (const [i,row] of rows.entries()) {
    if (row.existing.length) {
      previous=Math.max(previous,row.existing.at(-1).index);
      continue;
    }
    const next=rows.slice(i+1).find(r=>r.existing.length)?.existing[0].index;
    row.position=previous>=0?previous+1:next ?? cells.length;
    if (next!==undefined && next<=previous) row.reason='Existing steps are out of order or share a cell';
    if (row.key==='step-0' && row.code && cells.slice(0,row.position).some(cell=>
      cell.type==='code' && /^import spectrochempy as scp\s*$/m.test(cell.source))) {
      row.code=row.code.replace(/^import spectrochempy as scp\n\n/,'');
    }
    const read=rows.find(r=>r.block===row.block && r.key==='step-0');
    row.selected=!!row.code && !row.reason && !read?.reason;

  }
  return {cells,rows};
}

export function insertWorkflow(widget,study,plan) {
  const notebook=widget.content, model=widget.context.model, shared=model?.sharedModel;
  if (widget.isDisposed || !model || model!==notebook.model || widget.context.path!==study.notebook ||
      JSON.stringify(snapshot(notebook))!==JSON.stringify(plan.cells)) {
    throw new Error('The notebook changed. Preview the workflow again.');
  }
  if (model.readOnly || widget.context.contentsModel?.writable===false || !shared?.insertCells || !shared.transact) {
    throw new Error('The study notebook is read-only.');
  }
  const additions=[];
  for (const row of plan.rows) {
    if (row.reason || row.existing.length || !row.selected) continue;
    if (row.block.cell_links?.[row.key]?.length || !(row.manual?row.markdown:row.code)?.trim()) {
      throw new Error('Check the selected steps and preview again.');
    }
    const cells=[];
    if (row.manual || row.includeText && row.markdown.trim()) cells.push({cell_type:'markdown',metadata:{},source:row.markdown});
    if (!row.manual) cells.push({cell_type:'code',metadata:{},source:row.code,execution_count:null,outputs:[]});
    additions.push({row,cells});
  }
  if (!additions.length) return 0;
  shared.transact(()=>{
    for (const {row,cells} of [...additions].reverse()) {
      const inserted=shared.insertCells(row.position,cells);
      linkCell(row.block,row.key,inserted.at(-1).id);
    }
  });
  notebook.activeCellIndex=additions[0].row.position;
  return additions.reduce((total,x)=>total+x.cells.length,0);
}
