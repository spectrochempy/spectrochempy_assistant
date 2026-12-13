import {readerCall} from './read-hints.js';

// Display only. Navigation and insertion still use physical indices and stable IDs.
export function cellLabels(cells) {
  let number=0;
  return Array.from({length:cells?.length || 0},(_,i)=>{
    const cell=cells.get ? cells.get(i) : cells[i];
    if (cell.type==='code') return 'Code cell '+(++number);
    const kind=cell.type==='markdown'?'Markdown':'Raw';
    const text=(cell.source ?? cell.sharedModel.getSource()).trim().split('\n',1)[0].replace(/^#+\s*/,'');
    return text ? kind+' · '+(text.length>36?text.slice(0,35)+'…':text) : kind;
  });
}

// Links are notebook-local bookmarks. No execution counts, code or output leave the editor.
export function locateCell(notebook, id) {
  const cells = notebook?.model?.cells;
  if (!cells || !/^[a-zA-Z0-9_-]{1,64}$/.test(id || '')) return -1;
  let found = -1;
  for (let i=0; i<cells.length; i++) {
    if (cells.get(i).id !== id) continue;
    if (found >= 0) return -1;
    found = i;
  }
  return found;
}

export function linkCell(block, key, id) {
  const ids = block.cell_links?.[key] || [];
  if (ids.includes(id) || ids.length >= 32) return false;
  block.cell_links ||= {};
  block.cell_links[key] = [...ids,id];
  return true;
}

export function unlinkCell(block, key, id) {
  const ids = block.cell_links[key].filter(value => value !== id);
  if (ids.length) block.cell_links[key] = ids;
  else delete block.cell_links[key];
}

// Intentionally narrow hints for the active cell. A call in source is never
// evidence that it ran, succeeded or even refers to a particular live object.
export function suggestSteps(cell) {
  if (cell?.type !== 'code') return [];
  const text = cell.sharedModel.getSource();
  if (text.length > 50000 || /"""|'''|^\s*%%/m.test(text)) return [];
  const suggestions = new Map();

  for (const line of text.split('\n')) {
    const expression=line.replace(/^\s*(?:[A-Za-z_]\w*\s*=\s*)?/,'');
    const read=readerCall(expression);
    if (read) suggestions.set('general-import/step-0',{guide:'general-import',target:'step-0',call:'scp.'+read[1]+'(…)'});
    const call = expression.match(/^([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*\(/);
    if (!call) continue;
    const [,owner,method] = call;
    const add = (guide,target) => suggestions.set(guide + '/' + target,{guide,target,call:owner+'.'+method+'(…)' });
    if (/^plot(?:_\w+)?$/.test(method)) add('general-import','step-2');
    if (method === 'basc') add('general-baseline','step-2');
    if (owner === 'scp' && method === 'Baseline') add('general-baseline','step-1');
    if (method === 'pk' || method === 'pk_exp') add('nmr-fid1d','phase');
    if (method === 'fft') add('nmr-fid1d','transform');
    if (owner === 'scp' && method === 'PCA') add('general-pca','pca-prepare');
    if (owner === 'scp' && method === 'PLSRegression') add('general-pls','pls-fit');
    if (owner === 'scp' && method === 'MCRALS') add('general-mcr','mcr-constraints');
    if (method === 'fit' || method === 'fit_transform') {
      if (/^pca\d*$/i.test(owner)) add('general-pca','pca-fit');
      if (/^pls\d*$/i.test(owner)) add('general-pls','pls-fit');
      if (/^mcr(?:als)?\d*$/i.test(owner)) add('general-mcr','mcr-fit');
    }
    if (/^pls\d*$/i.test(owner) && method === 'predict') add('general-pls','pls-evaluate');
  }
  return [...suggestions.values()];
}

// Watch one visible editor. Rebind the text listener on a cell switch and
// coalesce typing bursts without moving notebook focus.
export function observeCells(notebook, refresh) {
  let timer, cell;
  const changed = () => {
    clearTimeout(timer);
    timer = setTimeout(refresh,250);
  };
  const select = () => {
    clearTimeout(timer);
    cell?.contentChanged?.disconnect(changed);
    cell = notebook.activeCell?.model;
    cell?.contentChanged?.connect(changed);
    refresh();
  };
  notebook.model.contentChanged?.connect(changed);
  notebook.activeCellChanged.connect(select);
  notebook.model.cells.changed.connect(changed);
  cell = notebook.activeCell?.model;
  cell?.contentChanged?.connect(changed);
  return () => {
    clearTimeout(timer);
    cell?.contentChanged?.disconnect(changed);
    notebook.model?.contentChanged?.disconnect(changed);
    notebook.activeCellChanged.disconnect(select);
    notebook.model?.cells?.changed.disconnect(changed);
  };
}

// Cache only while the notebook model is alive. Never send source or previews
// to the context service. A dismissal applies to one call and source revision.
const detections = new WeakMap();
async function suggestionKey(id,guide,target,source) {
  const bytes = new TextEncoder().encode(JSON.stringify([id,guide,target,source]));
  const hash = await crypto.subtle.digest('SHA-256',bytes);
  return Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join('');
}

export async function scanNotebook(notebook, ignored=[], rescan=false) {
  const cells = notebook.model.cells;
  const seen = new Set(), duplicate = new Set(), pending = [];
  for (let i=0; i<cells.length; i++) {
    const cell = cells.get(i);
    const id = cell.id;
    if (!/^[a-zA-Z0-9_-]{1,64}$/.test(id || '')) continue;
    if (seen.has(id)) duplicate.add(id);
    seen.add(id);
    if (cell.type !== 'code') continue;
    const source = cell.sharedModel.getSource();
    if (source.length > 50000) continue;
    let cached = detections.get(cell);
    if (rescan || cached?.source !== source || cached.id !== id) {
      const rows = suggestSteps(cell).map(async ({guide,target,call})=>({
        guide,target,call,id,source,key:await suggestionKey(id,guide,target,source)
      }));
      cached = {id,source,rows:Promise.all(rows)};
      detections.set(cell,cached);
    }
    if (cached.rows) pending.push(cached.rows.then(rows=>rows.map(row=>({...row,index:i}))));
  }
  const hidden = new Set(ignored);
  return (await Promise.all(pending)).flat().filter(row=>!duplicate.has(row.id) && !hidden.has(row.key));
}

export function currentSuggestion(notebook,row) {
  const index = locateCell(notebook,row.id);
  if (index < 0) return false;
  const cell = notebook.model.cells.get(index);
  return cell.type === 'code' && cell.sharedModel.getSource() === row.source;
}
