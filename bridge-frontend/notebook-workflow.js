import {readerCall} from './read-hints.js';

// Static, local evidence in notebook order. No kernel access or reliance on
// variable names, guide IDs, file names or pre-existing workflow templates.
function statements(source) {
  if (source.length>50000 || /"""|'''|^\s*%%/m.test(source)) return [];
  // Join only numeric slice assignments. Do not join arbitrary Python lines.
  return source.replace(/^([A-Za-z_]\w*)\[([\d,:+.\s-]+)\]\s*=\s*scp\.MASKED\b/gm,
    (_,name,slice)=>name+'['+slice.replace(/\s/g,'')+'] = scp.MASKED')
    .split('\n').filter(line=>/^[A-Za-z_]/.test(line));
}

// Display only simple literal settings. Do not copy arbitrary strings (paths,
// credentials) or mistake a nested keyword for a constructor option.
function literalOptions(args) {
  const values=[];
  const option=/\s*([A-Za-z_]\w*)\s*=\s*(\[[\d.,+ eE-]+\]|[+-]?(?:\d*\.)?\d+(?:[eE][+-]?\d+)?|True|False|None|"[^"\\]*"|'[^'\\]*'|[A-Za-z_]\w*)\s*(?:,|$)/y;
  while (option.lastIndex<args.length) {
    const match=option.exec(args);
    if (!match) break;
    const [,key,value]=match;
    if (/^[+\d.\[\-]|^(True|False|None)$/.test(value)) values.push(key+'='+value);
  }
  return values.join(', ').slice(0,160);
}

export function notebookWorkflows(cells) {
  const datasets=new Map(), models=new Map(), outputs=new Map(), series=[];
  const ids=new Set(), assignments=new Map();
  for (const [index,cell] of cells.entries()) {
    if (!/^[\w-]{1,64}$/.test(cell.id) || ids.has(cell.id)) return [];
    ids.add(cell.id);
    if (cell.type!=='code') continue;
    const add=(step)=>{if (!step.indices.includes(index)) step.indices.push(index);};
    for (const line of statements(cell.source)) {
      const assign=/^([A-Za-z_]\w*)\s*=\s*(?!=)(.*)$/.exec(line);
      const variable=assign?.[1], expression=assign?.[2] ?? line;
      // Resolve the right hand side before rebinding X in X = m.fit_transform(X).
      const fit=/^(\w+)\.(fit|fit_transform)\s*\(\s*([A-Za-z_]\w*)\s*(?:,|\))/.exec(expression);
      const input=fit?.[3];
      const origin=assignments.get(input);
      const parent=datasets.get(input) || outputs.get(input)?.data;
      const owner=/^(\w+)(?:\.|\s*$)/.exec(expression)?.[1];
      const result=models.get(owner)?.result || outputs.get(owner);
      const direct=result && /^\w+\.(?:inverse_)?transform\s*\(\s*([A-Za-z_]\w*)?\s*\)\s*(?:#.*)?$/.exec(expression);
      const argumentOrigin=direct && assignments.get(direct[1]);
      if (variable && variable!=='_') {
        assignments.set(variable,{index});
        datasets.delete(variable);
        models.delete(variable);
        outputs.delete(variable);
        const read=readerCall(expression);
        if (read) {
          const slice=/\)\s*(\[[\d,:+. -]+\])\s*(?:#.*)?$/.exec(expression)?.[1] || '';
          const data={name:variable,steps:[{text:'Read '+variable+' · scp.'+read[1]+'(…)'+slice,indices:[index]}],fits:0};
          datasets.set(variable,data);
          series.push(data);
          continue;
        }
        const ctor=/^scp\.((?:[A-Za-z_]\w*\.)*[A-Z]\w*)\s*\(([^()]*)\)\s*(?:#.*)?$/.exec(expression);
        if (ctor) {
          models.set(variable,{name:ctor[1],options:literalOptions(ctor[2]),index});
          continue;
        }
      }
      const mask=/^(\w+)\[([\d,:+. -]+)\]\s*=\s*scp\.MASKED\b/.exec(line);
      if (mask) {
        const data=datasets.get(mask[1]) || outputs.get(mask[1])?.data;
        if (data) data.steps.push({text:'Mask '+mask[1]+'['+mask[2]+']',indices:[index]});
        continue;
      }
      if (fit) {
        const model=models.get(fit[1]);
        if (!model || input===fit[1]) continue;
        delete model.result;
        let data=parent;
        if (!data && origin!==undefined && !models.has(input)) {
          // A constructed or externally prepared input has no known reader.
          // Link only its last assignment, never invent a data source.
          data={name:input,steps:[{text:'Input '+input+' · last assignment',indices:[origin.index]}],fits:0};
          if (variable!==input) datasets.set(input,data);
          series.push(data);
        }
        if (!data) continue;
        const step={text:'Fit '+(++data.fits)+' · '+model.name+' on '+input+
          (model.options?' · '+model.options:''),fitIndex:index,indices:[model.index]};
        add(step);
        data.steps.push(step);
        model.result={data,step,index,number:data.fits,origin};
        if (variable && variable!=='_' && fit[2]==='fit_transform' &&
            /^\w+\.fit_transform\s*\([^()]*\)\s*(?:#.*)?$/.test(expression)) {
          outputs.set(variable,model.result);
        }
        continue;
      }
      if (!owner) continue;
      const dataset=datasets.get(owner);
      if (dataset) {
        const plot=/^\w+\.(plot\w*)\s*\(/.exec(expression);
        if (plot) dataset.steps.push({text:'Plot '+owner+' · '+plot[1]+'(…)',datasetPlot:true,indices:[index]});
        else if (/^\w+\s*$/.test(expression)) add(dataset.steps.at(-1));
        continue;
      }
      if (!result) continue;
      const transform=/^\w+\.(?:inverse_)?transform\s*\(/.test(expression);
      // transform(test) after fit(train) must not carry the training input
      // forward. Compare assignment identities, even for reused variable names.
      if (direct && variable && variable!=='_' &&
          (!direct[1] || result.origin===argumentOrigin)) outputs.set(variable,result);
      const plot=/\.plot(?:_\w+)?\s*\(/.test(expression);
      if (!transform && !plot && !/^\w+(?:\.\w+)*\s*$/.test(expression)) continue;
      if (!result.review) {
        result.review={text:'Inspect fit '+result.number,indices:[],plots:0};
        result.data.steps.splice(result.data.steps.indexOf(result.step)+1,0,result.review);
      }
      if (plot) result.review.plots++;
      add(result.review);
    }
  }
  return series.filter(data=>data.fits>=1 && data.steps.every(step=>step.text.length<=2000)).map(data=>({
    name:data.name,fits:data.fits,steps:data.steps.map(step=>({
      ...step,text:step.plots ? step.text+' · '+step.plots+(step.plots===1?' plot':' plots') : step.text,
      ids:step.indices.map(i=>cells[i].id)
    }))
  }));
}

// Keep the full code-oriented labels for links, editing and review.
export function workflowPreview(path) {
  const methods=new Set();
  const labels=path.steps.map(({text})=>{
    const fit=/^Fit (\d+) · ([\w.]+)(?: on [^·]+?)?(?: · (.+))?$/.exec(text);
    if (fit) {
      const [,number,method,options]=fit;
      methods.add(method);
      const count=/^n_components\s*=\s*([1-9]\d*)$/.exec(options)?.[1];
      const detail=count ? count+(count==='1'?' component':' components') : options;
      return (path.fits>1?'Fit '+number+' · ':'Fit ')+method+(detail?' · '+detail:'');
    }
    if (/^Input /.test(text)) return text.split(' · ')[0];
    if (/^(Read|Plot) \w+ · (?:scp\.|plot\w*\()/.test(text)) return text.split(' · ')[0];
    return path.fits===1 ? text.replace(/^Inspect fit 1\b/,'Inspect results') : text;
  });
  const title=path.title || (methods.size ? [...methods].join(' + ')+' analysis' : 'Notebook analysis');
  return {title:title.length<=80?title:'Notebook analysis',labels};
}

export function workflowLinks(candidate) {
  return Object.fromEntries(candidate.steps.map((step,i)=>['step-'+i,step.ids]));
}

export function alreadyLinked(candidate,guides) {
  // Moving a step in the editor must not suggest a duplicate method.
  return guides.some(block=>{
    if (block.id!=='custom') return false;
    const groups=Object.values(block.cell_links || {});
    return [...candidate.steps].sort((a,b)=>b.ids.length-a.ids.length).every(step=>{
      const match=groups.findIndex(ids=>step.ids.every(id=>ids.includes(id)));
      if (match<0) return false;
      groups.splice(match,1);
      return true;
    });
  });
}

// Only extend a uniquely identified method. Never replace user-edited steps.
export function plotUpdate(path,guides) {
  const matches=[];
  for (const block of guides) {
    if (block.id!=='custom' || !block.steps || block.steps.length>=path.steps.length) continue;
    const insertions=[];
    let i=0;
    for (const [index,step] of path.steps.entries()) {
      if (block.steps[i]?.text===step.text &&
          step.ids.every(id=>block.cell_links?.['step-'+i]?.includes(id))) i++;
      else if (step.datasetPlot) insertions.push(index);
      else break;
    }
    if (i===block.steps.length && i+insertions.length===path.steps.length)
      matches.push({block,insertions});
  }
  return matches.length===1 ? matches[0] : null;
}

// Notebook evidence only. A recorded count can survive a kernel restart.
// A fresh prefix needs strictly increasing counts in document order.
function stalePCA(source,outputs) {
  // A variance threshold can resolve to any rank. Compare only an explicitly
  // requested integer with SpectroChemPy's plain-text AnalysisResult.
  const rank=/^\w+\s*=\s*scp\.PCA\(\s*n_components\s*=\s*([1-9]\d*)\s*\)/m.exec(source)?.[1];
  if (!rank) return false;
  for (let i=0;i<outputs?.length;i++) {
    const text=outputs.get(i).data?.['text/plain'];
    const recorded=/^AnalysisResult\s+estimator: PCA\s+parameters:\s+n_components: (\d+)\s/.exec(text)?.[1];
    if (recorded && recorded!==rank) return true;
  }
  return false;
}

export function executionEvidence(cells,models) {
  const paths=notebookWorkflows(cells);
  const remaining=[];
  let previous=0;
  const evidence=new Map();

  for (const [i,cell] of cells.entries()) {
    const model=models.get(i);
    let status=null;
    if (cell.type==='code' && cell.source.trim()) {
      const count=model.executionCount;
      if (model.executionState==='running') status='Running';
      else if (model.isDirty && count) status='Edited';
      else if (hasError(model.outputs)) status='Error';
      else if (!count) status='No run recorded';
      else if (stalePCA(cell.source,model.outputs)) status='Edited';
      else if (remaining.length || count<=previous) status='To rerun';
      else status='Run recorded';
      if (status!=='Run recorded') remaining.push(i);
      previous=count;
    }
    evidence.set(cell.id,evidence.has(cell.id)?'Check link':status);
  }
  return {cells,paths,evidence,remaining};
}

function hasError(outputs) {
  for (let i=0;i<outputs?.length;i++) if (outputs.get(i).type==='error') return true;
  return false;
}

export function stepExecution(ids,evidence) {
  if (!ids?.length || !evidence) return null;
  const states=new Set(ids.map(id=>evidence.has(id)?evidence.get(id):'Check link'));
  states.delete(null); // Markdown and raw bookmarks
  if (!states.size) return null;
  for (const status of ['Error','Check link','Running','Edited','To rerun']) {
    if (states.has(status)) return status;
  }
  return states.size>1?'Partial':[...states][0];
}

// Preserve the richer reader, mask and plot links where the local scanner
// already identified a fit. Match occurrences, including repeated fits.
export function withAnalysis(paths,cells,fits) {
  if (!fits.length) return paths;
  if (new Set(cells.map(c=>c.id)).size!==cells.length || cells.some(c=>!/^[\w-]{1,64}$/.test(c.id))) return [];
  // Cell IDs cannot distinguish two fits in one cell. When a constructor
  // is reused the line scanner can also attach a plot to an earlier fit.
  // Partition only colliding occurrences. Keep independent local workflows
  // intact, including their reader, masks and parameter annotations.
  const groups=[];
  for (const fit of fits) {
    const group=[fit];
    for (let i=groups.length-1;i>=0;i--) {
      if (groups[i].some(f=>f.index===fit.index || f.constructor===fit.constructor))
        group.unshift(...groups.splice(i,1)[0]);
    }
    groups.push(group);
  }
  const local=paths.flatMap(path=>path.steps.filter(step=>step.fitIndex!==undefined));
  const collisions=groups.filter(g=>g.length>1 && (
    new Set(g.map(f=>f.index)).size!==g.length ||
    g.some(f=>!local.some(step=>matchesFit(step,f)))
  ));
  const shared=new Set(collisions.flat().map(f=>f.index));
  const retained=paths.map(path=>{
    const removed=new Set();
    for (const step of path.steps) {
      const match=/^Fit (\d+) · /.exec(step.text);
      if (match && shared.has(step.fitIndex)) removed.add(match[1]);
    }
    const steps=path.steps.filter(step=>!removed.has(/^(?:Fit|Inspect fit) (\d+)\b/.exec(step.text)?.[1]));
    if (removed.size) {
      let number=0;
      for (const [i,step] of steps.entries()) {
        if (step.fitIndex!==undefined) number++;
        const text=step.text.replace(/^(Fit|Inspect fit) \d+\b/,(_,kind)=>kind+' '+number);
        if (text!==step.text) steps[i]={...step,text};
      }
    }
    return {...path,steps,fits:path.fits-removed.size};
  }).filter(path=>path.fits);
  const result=mergeFits(retained,cells,fits.filter(f=>!shared.has(f.index)),false);
  for (const group of collisions) {
    group.sort((a,b)=>fits.indexOf(a)-fits.indexOf(b));
    result.push(...mergeFits([],cells,group,true));
  }
  return result;
}

function matchesFit(step,fit) {
  return fit.simple!==false && step.fitIndex===fit.index && step.indices[0]===fit.constructor &&
    step.text.split(' · ')[1]===fit.method+' on '+fit.inputs[0]?.[0];
}

function mergeFits(paths,cells,fits,grouped) {
  const known=paths.flatMap(path=>path.steps.filter(step=>step.text.startsWith('Fit ')).map(step=>({path,step})));
  const extra=[];
  for (const fit of fits) {
    const {index,constructor,inputs,method,inspect}=fit;
    const step=(text,links)=>{
      const indices=[...new Set(links)].sort((a,b)=>a-b);
      return {text,indices,ids:indices.map(i=>cells[i].id)};
    };
    const settings=[fit.options,fit.stages?.join(' → ')].filter(Boolean).join(' · ');
    const names=inputs.map(([name])=>name.slice(0,80)).join(', ');
    const groupedInputs=new Map();
    for (const [name,i] of inputs) if (i!=null) {
      if (!groupedInputs.has(i)) groupedInputs.set(i,[]);
      groupedInputs.get(i).push(name.slice(0,80));
    }
    const steps=Array.from(groupedInputs,([i,names])=>step('Input '+names.join(', ')+' · last assignment',[i]));
    const match=known.findIndex(({step})=>matchesFit(step,fit));
    if (match>=0) {
      const [{path,step:local}]=known.splice(match,1);
      if (inputs.length>1) {
        const input=path.steps.find(s=>s.text.startsWith('Input '+inputs[0][0]+' · '));
        const sameCell=inputs.filter(([,i])=>input?.indices.includes(i));
        if (sameCell.length>1) input.text='Input '+sameCell.map(([n])=>n.slice(0,80)).join(', ')+' · last assignment';
      }
      const [number,model,options]=local.text.split(' · ');
      local.text=[number,inputs.length>1?method+' on '+names:model,options || settings].filter(Boolean).join(' · ');
      const linked=new Set(path.steps.flatMap(item=>item.indices));
      const position=path.steps.indexOf(local);
      const missing=inspect.filter(i=>!linked.has(i));
      if (missing.length) path.steps.splice(position+1,0,step('Inspect '+method,missing));
      path.steps.splice(position,0,...steps.filter(item=>!linked.has(item.indices[0])));
      continue;
    }
    const number=grouped?extra.length+1:1;
    steps.push(step('Fit '+number+' · '+method+(names?' on '+names:'')+(settings?' · '+settings:''),[constructor,index]));
    if (inspect.length) steps.push(step('Inspect fit '+number,inspect));
    extra.push({name:method,fits:1,steps});
  }
  if (grouped) {
    const seen=new Set();
    const steps=extra.flatMap(path=>path.steps).filter(step=>{
      const key=JSON.stringify(step);
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
    return [{name:[...new Set(extra.map(path=>path.name))].join(', ').slice(0,100),fits:fits.length,steps}];
  }
  return [...paths,...extra];
}

// Cell references are hints from source order. Keep the explicit fit groups
// (including repeated fits) and supplement them with linked operations.
export function analyzedPaths(cells,{fits=[],operations=[]}={}) {
  const paths=withAnalysis(notebookWorkflows(cells),cells,fits);
  if (!operations.length) return paths;
  if (new Set(cells.map(c=>c.id)).size!==cells.length || cells.some(c=>!/^[\w-]{1,64}$/.test(c.id))) return [];
  const nodes=new Map(operations.map(op=>[op.index,op]));
  const covered=new Set();
  const fitCells=new Set(fits.map(f=>f.index));
  const neighbors=new Map(operations.map(op=>[op.index,new Set()]));
  for (const {index,parents} of operations) for (const parent of parents) {
    if (!nodes.has(parent)) continue;
    neighbors.get(index).add(parent);
    neighbors.get(parent).add(index);
  }
  const link=({index,calls,plots,output,reader})=>{
    const ids=[cells[index].id], indices=[index];
    const actions=calls.filter(c=>!(/^(plot|multiplot$|read_|read$|legend$|set_title$)/.test(c)));
    const parts=[];
    if (reader) parts.push('Read '+reader);
    if (actions.length) {
      const result=actions.length===1 && output && output!==reader?' → '+output:'';
      parts.push(actions.slice(0,4).join(', ')+(actions.length>4?', …':'')+result);
    }
    if (plots) {
      const plot=calls.find(c=>/^plot|^multiplot$/.test(c));
      parts.push(plots>1?plots+' plot calls':plot && plot!=='plot'?plot+'(…)':'Plot');
    }
    if (!parts.length && output) parts.push('Prepare '+output);
    return {text:parts.join(' · '),ids,indices,...(plots && !actions.length && !reader?{datasetPlot:true}:{})};
  };
  for (const path of paths) {
    const linked=new Set(path.steps.flatMap(step=>step.indices));
    const related=new Set(linked);
    for (const step of path.steps) {
      const op=nodes.get(step.indices[0]);
      if (!op) continue;
      if (step.text.startsWith('Input ') && !fitCells.has(op.index)) {
        const detail=link({...op,output:null}).text;
        if (detail) step.text=step.text.replace(' · last assignment','')+' · '+detail;
      }
    }
    // Walk upstream to include earlier processing and input figures. Do
    // not cross another estimator's fit to claim its outputs.
    for (const index of related) for (const p of nodes.get(index)?.parents || []) {
      if (!fitCells.has(p)) related.add(p);
    }
    const derived=new Set([...linked].filter(i=>fitCells.has(i)));
    for (const op of operations) {
      if (fitCells.has(op.index)) continue;
      if (op.parents.some(p=>derived.has(p))) derived.add(op.index);
      if (derived.has(op.index) || (op.plots && op.parents.some(p=>related.has(p)))) related.add(op.index);
    }
    for (const index of [...related].sort((a,b)=>a-b)) {
      covered.add(index);
      const op=nodes.get(index);
      if (linked.has(index) || !op || (!op.plots && !op.calls.length)) continue;
      const step=link(op);
      if (!step.text) continue;
      if (op.plots && derived.has(index) && path.fits===1) {
        const inspect=path.steps.find(s=>s.text.startsWith('Inspect fit 1'));
        if (inspect) {
          inspect.indices=[...inspect.indices,index].sort((a,b)=>a-b);
          inspect.ids=inspect.indices.map(i=>cells[i].id);
          continue;
        }
      }
      const next=path.steps.findIndex(s=>s.indices[0]>index);
      path.steps.splice(next<0?path.steps.length:next,0,step);
    }
    for (const step of path.steps) if (step.text.startsWith('Inspect fit ')) {
      const plots=step.indices.reduce((n,i)=>n+(nodes.get(i)?.plots || 0),0);
      if (plots) step.text=step.text.split(' · ')[0]+' · '+plots+(plots===1?' plot':' plots');
    }
  }
  // An import, processing chain and plots can form a workflow without fit().
  for (const {index} of operations) {
    if (covered.has(index)) continue;
    const group=new Set([index]);
    for (const i of group) {
      covered.add(i);
      for (const j of neighbors.get(i)) if (!covered.has(j)) group.add(j);
    }
    const ops=[...group].sort((a,b)=>a-b).map(i=>nodes.get(i));
    const plotOnly=ops.every(op=>op.calls.every(c=>c.startsWith('plot') || c==='multiplot'));
    if (!ops.some(op=>op.plots || (op.output && op.calls.some(c=>/^[a-z]/.test(c) && !c.startsWith('read'))))) continue;
    const steps=ops.map(link).filter(step=>step.text);
    if (!steps.length) continue;
    const name=ops.find(op=>op.output)?.output || 'Data';
    const title=plotOnly?'Visualization':ops.some(op=>op.nmr)?'NMR processing':name+' processing';
    paths.push({name,title,fits:0,steps});
  }
  return paths;
}

// A cell can belong to several steps within a method. Competing methods
// or a bookmark chosen by the researcher require explicit review.
export function automaticPaths(paths,state,analysis) {
  if (state.manualWorkflow || !Array.isArray(analysis?.operations) || !Array.isArray(analysis.fits)) return [];
  const excluded=new Set(state.excludedCells);
  const owners=new Map();
  for (const block of state.guides) for (const id of Object.values(block.cell_links || {}).flat()) {
    owners.set(id,owners.has(id) && owners.get(id)!==block ? null : block);
  }
  const uses=new Map();
  for (const path of paths) for (const id of new Set(path.steps.flatMap(s=>s.ids)))
    uses.set(id,(uses.get(id)||0)+1);
  const eligible=[];
  for (const path of paths) {
    if (alreadyLinked(path,state.guides) || !path.steps.length || path.steps.length>32 ||
        path.steps.some(s=>!s.text.trim() || s.text.length>2000 || !s.ids.length || s.ids.length>32 ||
          new Set(s.ids).size!==s.ids.length)) continue;
    const ids=path.steps.flatMap(s=>s.ids);
    if (ids.some(id=>excluded.has(id) || uses.get(id)>1)) continue;
    if (path.fits) {
      const fits=path.steps.filter(s=>s.text.startsWith('Fit '));
      if (!fits.length || fits.some(s=>!analysis.fits.some(f=>
          s.indices.includes(f.index) && s.indices.includes(f.constructor) &&
          s.text.split(' · ')[1]?.split(' ')[0]===f.method))) continue;
    } else if (path.title==='Visualization' || path.steps.length===1 && path.title!=='NMR processing') continue;
    const update=plotUpdate(path,state.guides);
    if (ids.some(id=>owners.has(id) && owners.get(id)!==update?.block)) continue;
    if (update && (update.insertions.some(i=>path.steps[i].ids.some(id=>owners.has(id))) ||
        update.block.steps.some(s=>!s.enabled))) continue;
    eligible.push({path,update});
  }
  // Do not arbitrarily pick the first methods when the study is nearly full.
  const fitsLimit=eligible.filter(e=>!e.update).length+state.guides.length<=8;
  return eligible.filter(e=>e.update || fitsLimit);
}
