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

export function comparisonView(element,versions,workflow=false) {
  const root=element('div','scpy-run-comparison');
  const selectors=element('div','scpy-run-pair');
  const content=element('div','scpy-run-outputs');
  root.append(element('p','',workflow ?
    'Only executed cells are shown. Rows match by cell ID. Inputs and preprocessing may differ.' :
    'Saved displays only. Check inputs and preprocessing before interpreting differences.'),selectors,content);
  const pickers=[];
  const draw=()=>{
    const [a,b]=pickers.map(p=>versions[Number(p.value)]);
    for (const [side,picker] of pickers.entries())
      for (const option of picker.options) option.disabled=option.value===pickers[1-side]?.value;
    content.replaceChildren();
    for (const pair of pairedCells(a,b,workflow)) {
      const row=element('div','scpy-run-pair');
      for (const cell of pair.slice(0,pickers.length)) {
        const part=element('section','');
        if (!cell) part.append(element('p','scpy-assistant-muted','Cell absent from this run'));
        else {
          part.append(element('pre','scpy-run-source',cell.source));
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
        row.append(part);
      }
      content.append(row);
    }
  };
  const labels=versions.map((v,i)=>workflow ?
    '#'+(i+1)+' · '+(v.cells.find(c=>c.analysis)?.analysis.split('\n')[0] || v.cells.length+' cells')+' · '+new Date(v.saved).toLocaleString() : runLabel(v,i));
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
