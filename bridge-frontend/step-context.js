// Presentation only. Keep the study's step identity, text and order intact.
export function stepLocations(cells) {
  const locations=new Map();
  let section='';
  for (const [index,cell] of cells.entries()) {
    if (cell.type==='markdown') {
      let fence='';
      for (const line of cell.source.split('\n')) {
        const marker=/^ {0,3}(`{3,}|~{3,})/.exec(line)?.[1];
        if (marker && !fence) { fence=marker; continue; }
        if (fence) {
          if (marker?.startsWith(fence) && line.trim()===marker) fence='';
          continue;
        }
        const title=/^ {0,3}#{1,6}\s+(.+?)\s*$/.exec(line)?.[1];
        if (title) section=title.replace(/^\d+(?:\.\d+)*\s*[·.)–—:-]\s+/,'').replace(/\s+#+$/,'').slice(0,150);
      }
    }
    locations.set(cell.id,locations.has(cell.id)?null:{index,section,cell});
  }
  return ids=>{
    const linked=ids.map(id=>locations.get(id)).filter(Boolean);
    return linked.find(x=>x.cell.type==='code') || linked[0];
  };
}

// Read only short, known scalar fields. Never render HTML from notebook outputs.
export function lastDisplay(model) {
  const outputs=model?.outputs;
  if (!outputs?.length) return [];
  const output=outputs.get(outputs.length-1);
  if (output.type!=='execute_result') return [];
  const text=output.data?.['text/plain'];
  if (typeof text!=='string' || text.length>32000) return [];
  const shape=/^NDDataset: .*?\(shape: \(y:(\d+), x:(\d+)\)\)/.exec(text);
  if (shape) return [shape[1]+' × '+shape[2]];
  if (text.startsWith('AnalysisResult\n')) {
    return [...text.matchAll(/^ +([a-zA-Z_]\w{0,31}) \((\d+), (\d+)\)$/gm)].slice(0,4)
      .map(([,name,y,x])=>name+' '+y+' × '+x);
  }
  const html=output.data?.['text/html'];
  if (!text.startsWith('<spectrochempy.utils.meta.Meta ') || typeof html!=='string' || html.length>32000) return [];
  const fields=/class=['"]meta-name['"]>(\w{1,40})<\/div><div>:<\/div><div class=['"]meta-value['"]>(True|False|[-+.\deE]{1,32})<\/div>/g;
  const scalars=part=>[...part.matchAll(fields)].slice(0,6).map(([,name,v])=>
    name.replaceAll('_',' ')+' = '+(Number.isFinite(Number(v))?Number(Number(v).toPrecision(6)):v));
  if (!html.includes('<details')) {
    const start=/class=['"]meta-name['"]>(?:depart_par_minute|start_per_minute)<\/div><div>:<\/div><div class=['"]meta-value['"]>\(([-+.\deE, ]{1,100})\)<\/div>/.exec(html);
    return [...(start?['Starting rates · '+start[1]+' min⁻¹']:[]),...scalars(html)];
  }
  // One level of named groups only. Never flatten nested trial results.
  const groups=html.split('<details>');
  if (groups.length>5 || groups.length<2) return [];
  const rows=[];
  for (const group of groups.slice(1)) {
    const name=/^<summary>([\w.-]{1,48})<\/summary>/.exec(group)?.[1];
    if (!name || group.split('</details>').length!==2) return [];
    const values=scalars(group.split('</details>')[0]);
    if (values.length) rows.push(name+' — '+values.join(' · '));
  }
  return rows;
}

export function csvRecordedShape(model) {
  const outputs=model?.outputs;
  if (!outputs?.length || model.isDirty) return;
  const output=outputs.get(outputs.length-1);
  const count=output.executionCount ?? output.toJSON?.().execution_count;
  if (output.type!=='execute_result' || !Number.isInteger(count) || count<=0 || count!==model.executionCount) return;
  return lastDisplay(model)[0]?.match(/^(\d+) × (\d+)$/)?.slice(1).map(Number);
}


export function stepFacts(calls,source) {
  const rows=[];
  for (const call of calls) {
    const k=call.kinetics;
    if (k) {
      rows.push(['Model',k.reactions.join(' · ')],['Initial concentrations',k.initial.join(' · ')],
        ['Starting rates',k.rates.map((v,i)=>'k'+(i+1)+'='+v).join(' · ')]);
    }
    if (call.components) rows.push(['Components',call.components.join(', ')]);
    if (call.constraints) rows.push(['Constraints',call.constraints.join(', ')]);
    if (/\.fit(_transform)?$/.test(call.name)) rows.push(['Fit',call.name+'('+call.arguments+')']);
    else if (call.output && !k) rows.push(['Output',(call.outputs || [call.output]).join(', ')+' ← '+call.name+'('+call.arguments+')']);
    else if (/\.plot\w*$/.test(call.name)) rows.push(['Plot',plotTitle(call,source) || call.name]);
  }
  return rows.slice(0,6);
}

export function stepLetter(n) {
  let label='';
  for (;n>0;n=Math.floor((n-1)/26)) label=String.fromCharCode(65+(n-1)%26)+label;
  return label;
}

export function plotTitle(call,source='') {
  return literalText(call.title_span,source);
}

function literalText(span,source) {
  if (!span) return '';
  const [line,start,end]=span;
  const bytes=new TextEncoder().encode(source.split('\n')[line-1] || '');
  const literal=new TextDecoder().decode(bytes.slice(start,end));
  return /^(["'])([^\\\n]{1,140})\1$/.exec(literal)?.[2] || '';
}

export function diagnostics(model) {
  const outputs=model?.outputs;
  const out=outputs?.length && outputs.get(outputs.length-1);
  if (out?.type!=='execute_result') return {};
  const html=out.data?.['text/html'], text=out.data?.['text/plain'];
  if (typeof html!=='string' || html.length>64000 || typeof text!=='string' ||
      !/^AnalysisResult\n +estimator: MCRALS\s/.test(text)) return {};
  const values={};
  const fields=/class="attr-name">(converged|n_iter|returned_iteration|reconstruction_error)<\/div><div>:<\/div><div class="attr-value">(True|False|[-+.\deE]{1,32})<\/div>/g;
  for (const [,key,value] of html.matchAll(fields)) {
    if (key in values) return {};
    if (key==='converged') {
      if (['True','False'].includes(value)) values[key]=value==='True';
    } else if (Number.isFinite(+value) && +value>=0) values[key]=+value;
  }
  return values;
}

export function resultLines(model,source) {
  const rows=lastDisplay(model);
  const name=/^\s*(\w+)\s*$/.exec(source.trim().split('\n').at(-1))?.[1];
  if (/^\d+ × \d+$/.test(rows[0])) return [(name?name+' · ':'')+'NDDataset '+rows[0]];
  const d=diagnostics(model);
  if (d.converged!==undefined) rows.unshift('ALS convergence · '+(d.converged?'Reached':'Not reached'));
  return rows.map(row=>row
    .replace(/^convergence ALS = (True|False)$/i,(_,v)=>'ALS convergence · '+(v==='True'?'Reached':'Not reached'))
    .replace(/^succes optimiseur = (True|False)$/i,(_,v)=>'Optimizer · '+(v==='True'?'Succeeded':'Failed'))
    .replace(/convergence = (True|False)/gi,(_,v)=>'Convergence · '+(v==='True'?'Reached':'Not reached'))
    .replace(/^iteration retenue = /i,'Returned iteration · ')
    .replace(/^(k\d+) par minute = (.+)$/i,'$1 = $2 min⁻¹'));
}

// Attribute a failure only to the outer notebook frame. A library frame or
// traceback from a different run cannot identify the failed assignment.
export function failedNames(model,rows=[]) {
  if (!rows.length || !model?.executionCount || model.isDirty) return [];
  for (let i=0;i<model.outputs.length;i++) {
    const out=model.outputs.get(i);
    if (out.type!=='error') continue;
    const trace=out.toJSON?.().traceback;
    if (!Array.isArray(trace)) return [];
    for (const frame of trace.slice(0,8)) {
      if (typeof frame!=='string') continue;
      const clean=frame.slice(0,1200).replace(/\x1b\[[0-9;]*m/g,'').trimStart();
      const match=/^Cell In\[(\d+)\], line (\d+)\b/.exec(clean);
      if (!match) continue;
      if (+match[1]!==model.executionCount) return [];
      const hits=rows.filter(([start,end])=>start<=+match[2] && end>=+match[2]);
      return hits.length===1?hits[0][2]:[];
    }
    return [];
  }
  return [];
}

// Inspect recorded messages locally. A warning does not imply execution failed.
export function cellMessages(model) {
  const warnings=new Set();
  let error='';
  if (model?.isDirty || model?.executionState==='running') return {error,warnings:[]};
  const clean=text=>String(text ?? '').slice(0,8192).replace(/\x1b\[[0-9;]*m/g,'').trim();
  const brief=text=>text.length>220?text.slice(0,219)+'…':text;
  for (let i=0;i<model?.outputs?.length;i++) {
    const out=model.outputs.get(i);
    if (out.type==='error' && !error) {
      const data=out.toJSON();
      error=brief([clean(data.ename),clean(data.evalue)].filter(Boolean).join(' · '));
    }
    if (out.type!=='stream' || warnings.size===3 || i>80) continue;
    const data=out.toJSON();
    if (data.name!=='stderr') continue;
    const text=Array.isArray(data.text)?data.text.slice(0,32).join(''):data.text;
    for (const line of clean(text).split('\n')) {
      const warning=/^(?:.*?:\d+:\s*)?([a-zA-Z_]*Warning):\s*(.+)$/.exec(line);
      const log=/^(?:\[[^\]]{1,80}\]\s*)?WARNING\s*[:|]\s*(.+)$/i.exec(line);
      if (warning) warnings.add(brief(warning[1]+' · '+warning[2]));
      else if (log) warnings.add(brief(log[1]));
      if (warnings.size===3) break;
    }
  }
  return {error,warnings:[...warnings]};
}

export function curveWarning({reference,positions,spans},source) {
  const names=positions.map((n,i)=>{
    const label=literalText(spans[i],source);
    return label ? n+' (“'+label+'”)' : String(n);
  });
  return 'Curves '+names.join(' and ')+' both use '+reference+' but have different labels.';
}
