import {captureCells} from './run-comparison.js';
// PCA display history is independent of the range of cells being executed.
const fitPattern=/^([A-Za-z_]\w*)\s*=\s*scp\.PCA\(\s*n_components\s*=\s*(\d*\.?\d+)\s*\)\s*\n(?:_\s*=\s*)?\1\.fit\(\s*([A-Za-z_]\w*)\s*\)(?:\s*\n\1\.result)?$/;
const plotPattern=/^(?:_\s*=\s*)?([A-Za-z_]\w*)\.(plot_scree|plot_score|plot_loadings|plot_loading|plot_scores)\(\s*\)$/;

export function pcaBranch(cells,block,fitId) {
  const index=cells.findIndex(c=>c.id===fitId);
  if (index<0 || cells[index].type!=='code' || new Set(cells.map(c=>c.id)).size!==cells.length) return null;
  const fit=fitPattern.exec(cells[index].source.trimEnd());
  if (!fit || fit[1]===fit[3] || fit[1]==='_' || fit[1]==='scp') return null;
  const links=Object.entries(block.cell_links || {}).filter(([key])=>block.steps[Number(key.slice(5))]?.enabled);
  if (!links.some(([,ids])=>ids.includes(fitId))) return null;
  const plots=[];
  for (let i=index+1;i<cells.length;i++) {
    const cell=cells[i];
    if (cell.type==='markdown') continue;
    const plot=plotPattern.exec(cell.source.trimEnd());
    if (cell.type!=='code' || plot?.[1]!==fit[1] || !links.some(([,ids])=>ids.includes(cell.id))) break;
    plots.push(i);
  }
  if (!plots.length) return null;
  return {index,fitId,plots,components:fit[2],model:fit[1],dataset:fit[3]};
}

export function captureBranch(branch,cells,models) {
  return captureCells([branch.index,...branch.plots],cells,models);
}

// Only vary the literal options of a generated fit on the same linked cells.
// Hand-written labels and the PCA-only snapshot eligibility rules stay separate.
export function fitIdentity(label) {
  const match=/^(Fit \d+ · [\w.]+ on \w+(?:, \w+)*)(?: · (.+))?$/.exec(label);
  if (!match) return;
  if (match[2] && !match[2].split(', ').every(option=>
    /^\w+\s*=\s*(?:[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?|True|False|None)$/.test(option))) return;
  return match[1];
}

export function workflowStepLabel(block,key,label,fits) {
  const step=block.steps[Number(key.slice(5))];
  return step?.generated_fit===true ? fits?.get(key)?.text || label : label;
}

// A bookmark on a PCA fit must not hide its history. Label refresh still
// requires exact links, including both cells for split constructors and fits.
export function pcaHistoryFits(scan,block) {
  const fits=new Map();
  for (const path of scan.paths) for (const fit of path.steps) {
    const identity=fitIdentity(fit.text);
    if (!identity?.includes(' · PCA on ') || fit.ids.length!==1) continue;
    const index=block.steps.findIndex((step,i)=>step.enabled &&
      fitIdentity(step.text)===identity && block.cell_links?.['step-'+i]?.includes(fit.ids[0]));
    if (index!==-1) fits.set('step-'+index,fit);
  }
  return fits;
}

export function currentFits(scan,block) {
  const fits=new Map();
  for (const path of scan.paths) for (const fit of path.steps) {
    const identity=fitIdentity(fit.text);
    if (!identity || !fit.ids.length) continue;
    const index=block.steps.findIndex((step,i)=>{
      const ids=block.cell_links?.['step-'+i];
      return step.enabled && fitIdentity(step.text)===identity &&
        ids?.length===fit.ids.length && fit.ids.every(id=>ids.includes(id));
    });
    if (index!==-1) fits.set('step-'+index,fit);
  }
  return fits;
}

// Capture every eligible display in one synchronous pass. A later network
// request can yield to edits or reruns in the live notebook.
export function captureCompletedBranches(branches,cells,models,evidence) {
  const snapshots=[];
  for (const entry of branches.values()) {
    const {branch}=entry;
    if ([branch.index,...branch.plots].every(i=>evidence.get(cells[i].id)==='Run recorded'))
      snapshots.push([entry,captureBranch(branch,cells,models)]);
  }
  return snapshots;
}
