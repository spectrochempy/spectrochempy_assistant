// Markdown is a clue for review. It never supplies executable source.
function gridHint(text) {
  if (!text || text.length>4000 || /[\x60~]/.test(text)) return null;
  const matches=[...text.matchAll(/\b(?:grille de|grid of|grid with)\s+([1-9]\d{0,8}(?:[ \u00a0\u202f]\d{3}){0,2})\s+points?\b/gi)];
  if (matches.length!==1) return null;
  const size=Number(matches[0][1].replace(/\s/g,''));
  return size<=1e8 ? size : null;
}

function displayedSize(model) {
  const outputs=model?.outputs;
  const out=outputs?.length && outputs.get(outputs.length-1);
  const text=out?.data?.['text/plain'];
  if (out?.type!=='execute_result' || typeof text!=='string' || text.length>4096) return null;
  return Number(/^NDDataset: \[complex\d+\].*?\(size: (\d{1,10})\)/.exec(text)?.[1]) || null;
}

export function fftHelp(scan,index,models) {
  const {cells,evidence,analysis}=scan;
  const op=analysis?.operations?.find(o=>o.index===index);
  if (!op?.fft_input || op.parents.length!==1) return null;
  const {source,limit,output,requested}=op.fft_input;
  const parent=op.parents[0];
  const reader=analysis.operations.find(o=>o.index===parent);
  const read=reader?.details?.[0];
  if (!reader?.nmr || reader.reader!==source || read?.output!==source ||
      !/^scp\.nmr\.read(?:_topspin)?$/.test(read.name) ||
      read.start!==1 || read.end!==1 || cells[parent].source.trim().split('\n').length!==2 ||
      cells[parent].source.trim().split('\n')[1].trim()!==source ||
      cells.slice(parent+1,index).some(c=>c.type==='code' && c.source.trim())) return null;
  const size=i=>evidence.get(cells[i].id)==='Run recorded'?displayedSize(models.get(i)):null;
  const input=size(parent), result=size(index);
  const md=cells[index-1];
  const target=md?.type==='markdown'?gridHint(md.source):null;
  const selected=input?Math.min(input,limit ?? input):null;
  return {source,output,parent,input,limit,selected,result,target,requested};
}

// Use the recorded Core diagnostic even when the size is a runtime expression.
// A NumPy "negative dimensions" error alone does not identify a short FFT.
export function shortTransform(error) {
  const match=/^ValueError · Requested (FFT|zero-fill) size \((-?\d{1,15})\) is smaller than the input length \((\d{1,15}) points\) on dimension '([a-zA-Z])'\. Use size >= (\d{1,15}) or explicitly slice the input first\.$/.exec(error);
  if (!match) return null;
  const [,operation,size,length,dimension,minimum]=match;
  if (+size>=+length || length!==minimum || +length<=0) return null;
  return {operation,requested:+size,available:+length,dimension};
}

// A static suggestion only. Ask the kernel for actual bounds on explicit request.
export function zoomCalls(operations,index) {
  const nmr=new Set(), spectra=new Set();
  for (const op of operations) {
    if (op.nmr || op.parents?.some(i=>nmr.has(i))) nmr.add(op.index);
    if (op.calls?.some(c=>c==='fft' || c==='pk') || op.parents?.some(i=>spectra.has(i))) spectra.add(op.index);
    if (op.index===index && nmr.has(index) && spectra.has(index)) {
      return (op.details || []).filter(c=>c.zoom_reference);
    }
  }
  return [];
}

export async function inspectPlotLimits(widget,reference) {
  const kernel=widget.sessionContext.session?.kernel;
  if (kernel?.status!=='idle') throw Error('Wait for an idle notebook kernel.');
  const expression="__import__('IPython.display',fromlist=['JSON']).JSON("+
    "__import__('scpy_installer_save_bridge.phase_preview',fromlist=['plot_limits']).plot_limits("+
    "get_ipython().user_ns,"+JSON.stringify(reference)+"))";
  const reply=await kernel.requestExecute({code:'',silent:true,store_history:false,allow_stdin:false,
    user_expressions:{zoom:expression}}).done;
  const result=reply.content.user_expressions?.zoom;
  const data=result?.data?.['application/json'];
  if (widget.isDisposed || widget.sessionContext.session?.kernel!==kernel || !Number.isFinite(data?.peak) ||
      !Array.isArray(data.limits) || data.limits.length!==2 || !data.limits.every(Number.isFinite)) {
    throw Error(result?.evalue || 'Check the current kernel and rerun the spectrum cells.');
  }
  return data;
}
