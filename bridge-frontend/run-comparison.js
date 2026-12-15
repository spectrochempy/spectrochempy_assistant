import {changedSpan} from './code-variants.js';

// Keep only inert representations, never HTML, JS, widgets or kernel objects.
export function captureCells(indices,cells,models) {
  return indices.map(i=>{
    const model=models.get(i);
    const outputs=[];
    for (let j=0;j<model.outputs.length;j++) {
      const item=model.outputs.get(j);
      if (item.type==='stream') {
        const {text,name}=item.toJSON();
        const value=Array.isArray(text)?text.join(''):text;
        if (typeof value==='string') outputs.push({text:(name==='stderr'?'[stderr] ':'')+value});
        continue;
      }
      const data=item.data;
      const text=data?.['text/plain'], png=data?.['image/png'];
      if (typeof text==='string' || typeof png==='string') outputs.push({
        ...(typeof text==='string'?{text}:{}),...(typeof png==='string'?{png}:{})
      });
    }
    return {id:cells[i].id,source:cells[i].source,count:model.executionCount,outputs};
  });
}

// Saved displays are evidence of what was shown, not reusable model objects.
export function runLabel(version,index) {
  const match=version.cells[0].source.match(/\bn_components\s*=\s*([.\d]+)/);
  const date=new Date(version.saved);
  return '#'+(index+1)+' · '+(match?'n_components='+match[1]:'PCA')+' · '+date.toLocaleString();
}

export function pairedCells(left,right,workflow=false) {
  // Keep the fit first. Match plots by kind and occurrence even after reordering.
  const rows=new Map();
  for (const [side,version] of [left,right].entries()) {
    const seen=new Map();
    version?.cells.forEach((cell,i)=>{
      const kind=workflow ? cell.id : i ? cell.source.match(/\.(plot_\w+)\(/)?.[1] || cell.id : 'Fit';
      const n=(seen.get(kind)||0)+1;
      seen.set(kind,n);
      const key=kind+'#'+n;
      if (!rows.has(key)) rows.set(key,[null,null]);
      rows.get(key)[side]=cell;
    });
  }
  return [...rows.values()];
}

function renderOutputs(element,part,cell) {
  if (cell.analysis) {
    part.append(element('strong','','Model at cell completion'),element('pre','',cell.analysis));
  }
  for (const output of cell.outputs) {
    if (output.png) {
      const image=element('img','');
      image.alt=cell.source;
      image.src='data:image/png;base64,'+output.png;
      part.append(image);
    } else if (output.text) part.append(element('pre','',output.text));
  }
  if (!cell.outputs.length) part.append(element('p','scpy-assistant-muted','No text or PNG recorded'));
}

// IDs survive edits and moves. Compare relative order only among shared
// IDs so a single insertion does not mark the entire notebook as moved.
export function layoutRows(left,right) {
  const versions=[left,right].filter(Boolean);
  const complete=versions.every(v=>v.layout);
  const maps=versions.map(v=>{
    const executed=new Map(v.cells.map(c=>[c.id,c]));
    let code=0;
    return new Map((v.layout || v.cells).map((cell,index)=>{
      const type=cell.type || 'code';
      const label=type==='code'?'Code cell '+(++code):type==='markdown'?'Markdown':'Raw';
      return [cell.id,{...cell,position:index+1,label,run:executed.get(cell.id)}];
    }));
  });
  const [a,b]=maps;
  const ids=new Set([...(b || a).keys(),...a.keys()]);
  const reordered=new Set();
  if (complete && b) {
    const common=[...a.keys()].filter(id=>b.has(id));
    // Both participants in a reversal have changed relative order.
    let max=0,min=Infinity;
    for (const id of common) {
      const n=b.get(id).position;
      if (n<max) reordered.add(id);
      max=Math.max(max,n);
    }
    for (const id of common.reverse()) {
      const n=b.get(id).position;
      if (n>min) reordered.add(id);
      min=Math.min(min,n);
    }
  }
  return [...ids].map(id=>{
    const cells=maps.map(m=>m.get(id));
    const [before,after]=cells;
    const changes=[];
    if (b && complete) {
      if (!before) changes.push('Added');
      else if (!after) changes.push('Removed');
      else {
        if (before.source!==after.source || before.type!==after.type) changes.push('Edited');
        if (reordered.has(id)) changes.push('Order changed');
      }
    }
    return {cells,changes};
  });
}

export function sourceNotebook(version) {
  if (!version.layout) throw Error('This run has no notebook version.');
  return {nbformat:4,nbformat_minor:5,metadata:{},cells:version.layout.map(({id,type,source})=>({
    id,cell_type:type,source,metadata:{},...(type==='code'?{execution_count:null,outputs:[]}:{})
  }))};
}

function showLayout(element,content,versions,recover) {
  const complete=versions.every(v=>v.layout);
  const rows=layoutRows(...versions);
  const changed=rows.filter(r=>r.changes.length);
  const list=element('div','');
  const controls=element('div','scpy-run-controls');
  if (versions.length===2 && complete) {
    const filter=element('input','');
    filter.type='checkbox';
    const label=element('label','');
    label.append(filter,' Changes only ('+changed.length+')');
    filter.onchange=()=>draw(filter.checked?changed:rows);
    controls.append(label);
  }
  if (!complete) controls.append(element('p','','Older history only includes executed cells. Missing records cannot establish a deletion.'));
  const actions=element('div','scpy-run-pair');
  if (recover) for (const v of versions) {
    const part=element('div','');
    if (v.layout) {
      const button=element('button','scpy-quiet','Restore as new notebook…');
      button.type='button';
      button.onclick=()=>{
        const create=element('button','scpy-quiet','Create copy');
        const cancel=element('button','scpy-quiet','Cancel');
        cancel.onclick=()=>part.replaceChildren(button);
        create.onclick=async()=>{
          create.disabled=cancel.disabled=true;
          try {
            const path=await recover(v);
            part.replaceChildren(element('p','','Saved in '+path));
          } catch (error) {
            part.replaceChildren(element('p','',error.message),button);
          }
        };
        part.replaceChildren(element('p','','Copy all cell sources into the study folder without outputs, metadata or attachments. The current notebook stays open and unchanged.'),cancel,create);
      };
      part.append(button);
    }
    actions.append(part);
  }
  content.append(controls,actions,list);
  function draw(items) {
    list.replaceChildren();
    if (!items.length) list.append(element('p','','No changes to cell sources or order.'));
    for (const {cells,changes} of items) {
      if (changes.length) list.append(element('strong','scpy-run-change',changes.join(' · ')));
      const row=element('div','scpy-run-pair');
      const spans=changes.includes('Edited') && changedSpan(cells[0].source,cells[1].source);
      for (const [side,cell] of cells.entries()) {
        const part=element('section','');
        row.append(part);
        if (!cell) {
          part.append(element('p','scpy-assistant-muted',complete?'Absent from this version':'No record'));
          continue;
        }
        const {run,source}=cell;
        const copy=element('button','scpy-quiet','Copy source');
        copy.type='button';
        copy.onclick=async()=>{
          try {await navigator.clipboard.writeText(source);copy.textContent='Copied';}
          catch {copy.textContent='Select text to copy';}
        };
        const status=run?'Executed ['+run.count+']':cell.type==='code'?'Not run here':'';
        const title=(versions[side].layout?'#'+cell.position+' · '+cell.label:'Code')+(status?' · '+status:'');
        part.append(copy,element('strong','',title));
        const pre=element('pre','scpy-run-source');
        if (spans) {
          const [start,middle,end]=spans[side];
          pre.append(start,element('mark','',middle),end);
        } else pre.textContent=source;
        part.append(pre);
        if (run) renderOutputs(element,part,run);
      }
      list.append(row);
    }
  }
  draw(rows);
}

export function comparisonView(element,versions,workflow=false,recover=null) {
  const root=element('div','scpy-run-comparison');
  const selectors=element('div','scpy-run-pair');
  const content=element('div','scpy-run-outputs');
  root.append(element('p','',workflow ?
    'Rows match by cell ID. Only cells executed in each run include results.' :
    'Saved displays only. Check inputs and preprocessing before interpreting differences.'),selectors,content);
  const pickers=[];
  const draw=()=>{
    const [a,b]=pickers.map(p=>versions[Number(p.value)]);
    for (const [side,picker] of pickers.entries())
      for (const option of picker.options) option.disabled=option.value===pickers[1-side]?.value;
    content.replaceChildren();
    if (workflow) return showLayout(element,content,[a,b].filter(Boolean),recover);
    for (const pair of pairedCells(a,b,workflow)) {
      const row=element('div','scpy-run-pair');
      for (const cell of pair.slice(0,pickers.length)) {
        const part=element('section','');
        if (!cell) part.append(element('p','scpy-assistant-muted','Cell absent from this run'));
        else {
          part.append(element('pre','scpy-run-source',cell.source));
          renderOutputs(element,part,cell);
        }
        row.append(part);
      }
      content.append(row);
    }
  };
  const labels=versions.map((v,i)=>workflow ?
    '#'+(i+1)+' · '+(v.cells.find(c=>c.analysis)?.analysis.split('\n')[0] || v.cells.length+' executed')+' · '+new Date(v.saved).toLocaleString() : runLabel(v,i));
  for (const i of versions.length>1?[versions.length-2,versions.length-1]:[0]) {
    const picker=element('select','');
    picker.setAttribute('aria-label',pickers.length?'Compare with':'First run');
    for (let j=labels.length-1;j>=0;j--) picker.append(new Option(labels[j],String(j)));
    picker.value=String(i);
    picker.onchange=draw;
    selectors.append(picker);
    pickers.push(picker);
  }
  draw();
  return root;
}

// A suggested attachment is a display match. It cannot prove where a live
// dataset came from, especially after restarting a kernel.
export function suggestedRun(versions,models,links) {
  const live=new Map();
  for (let i=0;i<models.length;i++) {
    const cell=models.get(i);
    if (cell.type==='code') live.set(cell.id,cell);
  }
  const required=links.filter(id=>live.has(id));
  if (!required.length) return -1;
  return versions.findLastIndex(({cells})=>
    required.every(id=>cells.some(c=>c.id===id)) &&
    cells.every(c=>{
      const model=live.get(c.id);
      return model && model.executionCount===c.count && !model.isDirty &&
        model.sharedModel.getSource()===c.source;
    }));
}
