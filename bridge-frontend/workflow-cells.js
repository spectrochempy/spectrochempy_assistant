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
  const add = (guide,target) => suggestions.set(guide + '/' + target,{guide,target});
  for (const line of text.split('\n')) {
    const call = line.match(/^\s*(?:[A-Za-z_]\w*\s*=\s*)?([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*\(/);
    if (!call) continue;
    const [,owner,method] = call;
    if (owner === 'scp' && /^read(?:_\w+)?$/.test(method)) add('general-import','step-0');
    if (/^plot(?:_\w+)?$/.test(method)) add('general-import','step-2');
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
  notebook.activeCellChanged.connect(select);
  notebook.model.cells.changed.connect(changed);
  cell = notebook.activeCell?.model;
  cell?.contentChanged?.connect(changed);
  return () => {
    clearTimeout(timer);
    cell?.contentChanged?.disconnect(changed);
    notebook.activeCellChanged.disconnect(select);
    notebook.model?.cells?.changed.disconnect(changed);
  };
}
