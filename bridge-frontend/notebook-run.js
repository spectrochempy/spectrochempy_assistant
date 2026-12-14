export function runRange(cells,start=0) {
  return cells.flatMap((cell,i)=>i>=start && cell.type==='code' && cell.source.trim()?[i]:[]);
}

export function preflight(widget,indices) {
  if (widget.isDisposed || widget.content.model.readOnly || widget.context.contentsModel?.writable===false)
    throw Error('Open an editable notebook to run cells.');
  for (const i of indices) {
    const cell=widget.content.model.cells.get(i);
    if (cell.type!=='code' || cell.getMetadata('editable')===false || cell.getMetadata('jupyter')?.source_hidden ||
        cell.getMetadata('execution')?.paused) throw Error('Check hidden cells and cell permissions before running.');
  }
}

export async function executeCells(widget,cells,indices,commands,current,onExecuted) {
  const notebook=widget.content;
  const kernel=widget.sessionContext.session?.kernel;
  const counts=cells.map((_,i)=>notebook.model.cells.get(i).executionCount);
  const check=()=>{
    if (!current() || !kernel || widget.isDisposed || widget.sessionContext.session?.kernel!==kernel ||
        kernel.status!=='idle' || notebook.model.readOnly || widget.context.contentsModel?.writable===false ||
        notebook.model.cells.length!==cells.length || cells.some(({id,source},i)=>{
          const model=notebook.model.cells.get(i);
          return model.id!==id || model.sharedModel.getSource()!==source || model.executionCount!==counts[i];
        })) throw Error('Notebook or kernel changed. Check the cells before continuing.');
  };
  check();
  for (const i of indices) {
    check();
    const cell=notebook.model.cells.get(i);
    preflight(widget,[i]);
    notebook.deselectAll();
    notebook.activeCellIndex=i;
    check();
    if (notebook.activeCell?.model!==cell || notebook.widgets.some(w=>w.model!==cell && notebook.isSelected(w)))
      throw Error('Check the notebook selection before running.');
    const result=await commands.execute('notebook:run-cell');
    counts[i]=cell.executionCount;
    if (result===false || !cell.executionCount || cell.isDirty || cell.sharedModel.getOutputs().some(o=>o.output_type==='error'))
      throw Error('Execution stopped. Inspect the cell before continuing.');
    check();
    if (onExecuted) {
      await onExecuted(i);
      check();
    }
  }
}


function scpImport(cells,all) {
  return all.find(i=>/^import[ \t]+spectrochempy[ \t]+as[ \t]+scp[ \t]*(?:#.*)?$/m.test(cells[i].source));
}

export function needsScpCheck(cells,index) {
  const cell=cells[index];
  if (cell?.type!=='code' || !cell.source.trim()) return false;
  const setup=scpImport(cells,runRange(cells));
  return setup!==undefined && setup<index;
}

// Only inspect a live namespace for an explicit run request. A saved execution
// count says nothing about whether this kernel has executed the import.
export async function prepareRun(kernel,cells,indices,clean=false) {
  const all=runRange(cells);
  const setup=scpImport(cells,all);
  const usesScp=indices.some(i=>/\bscp\s*\./.test(cells[i].source));
  const skipped=setup!==undefined && setup<indices[0];
  const check=!clean && skipped;
  const plan={indices};
  if (setup===undefined && usesScp)
    plan.warning='No standard scp import detected. Check for “import spectrochempy as scp” before running.';
  if (!check && kernel.status==='idle') return plan;
  if (!['starting','unknown','idle'].includes(kernel.status)) throw Error('Wait for the kernel to be ready.');
  const info=await kernel.info;
  const python=info?.language_info?.name?.toLowerCase()==='python';
  if (!python && kernel.status==='idle') return plan;
  if (!['starting','unknown','idle'].includes(kernel.status)) throw Error('Kernel changed. Review the cells again.');
  const reply=await kernel.requestExecute({
    code:'', silent:true, store_history:false, allow_stdin:false,
    user_expressions:check && python ? {has_scp:"'scp' in globals()"} : {}
  }).done;
  // JupyterLab may publish the idle transition just after the shell reply.
  const deadline=Date.now()+2000;
  while (kernel.status==='busy' && Date.now()<deadline)
    await new Promise(resolve=>setTimeout(resolve,30));
  if (!check || !python) return plan;
  const answer=reply.content.user_expressions?.has_scp;
  const present=answer?.status==='ok' && answer.data?.['text/plain'];
  if (present==='True') return plan;
  if (present!=='False') throw Error('Could not check scp. Run from the first cell or choose Clean run.');
  return {indices:all,warning:'scp is missing from this kernel. Run from the beginning to import SpectroChemPy and rebuild the notebook variables.'};
}

// Silent user expressions leave the input counter unchanged. A remote kernel
// without the bridge still provides ordinary cell displays.
export async function modelSummary(kernel,fits) {
  const names=fits.filter(f=>f.variable && /^[A-Za-z_]\w{0,79}$/.test(f.variable))
    .slice(0,8).map(f=>[f.variable,Number(!!f.result_only)]);
  if (!names.length) return '';
  try {
    if ((await kernel.info)?.language_info?.name?.toLowerCase()!=='python') return '';
    const expression="__import__('scpy_installer_save_bridge.notebook_analysis',fromlist=['capture']).capture(globals(),"+JSON.stringify(names)+")";
    const reply=await kernel.requestExecute({code:'',silent:true,store_history:false,allow_stdin:false,
      user_expressions:{models:expression}}).done;
    const deadline=Date.now()+2000;
    while (kernel.status==='busy' && Date.now()<deadline)
      await new Promise(resolve=>setTimeout(resolve,30));
    const text=reply.content.user_expressions?.models?.data?.['application/json']?.summary;
    return typeof text==='string'?text.slice(0,8000):'';
  } catch {
    return '';
  }
}
