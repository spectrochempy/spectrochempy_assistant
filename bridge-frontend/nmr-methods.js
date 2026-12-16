export const nmrMethods = {
  experiment: {title:'NMR · Create experiment',input:'fid',output:'experiment',
    hint:'Inspect an existing dataset with the SpectroChemPy NMR plugin. Requires import spectrochempy as scp. The original acquisition is preserved.',
    fields:[]},
  fft: {title:'1D NMR · Fourier transform',input:'fid',output:'spectrum',
    hint:'Choose a time-domain FID. Leave size blank to use all acquired points. A larger size adds zeros. 1K = 1024 points.',
    fields:[['size','FFT size (optional)','']]},
  pk: {title:'1D NMR · Phase correction',input:'spectrum',output:'phased',
    hint:'Choose a complex spectrum. Start at zero for an unchanged spectrum, then adjust with the phase tool in Help & results.',
    fields:[['phc0','Zero-order phase (°)','0'],['phc1','First-order phase (°)','0']]}
};

const reserved = new Set(('False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield __debug__ scp _').split(' '));
const identifier = s => typeof s==='string' && /^[A-Za-z_]\w{0,62}$/.test(s) && !reserved.has(s);

export function nmrDefaults(method,cells,index) {
  const options=nmrMethods[method];
  let input=options.input,experiment=false;
  const names=new Set();
  for (const [i,cell] of cells.entries()) {
    if (cell.type!=='code') continue;
    for (const line of cell.source.split('\n')) {
      const match=/^([A-Za-z_]\w*)\s*=(?!=)\s*(.*)/.exec(line);
      if (!match || !identifier(match[1])) continue;
      names.add(match[1]);
      if (i>index) continue;
      const isExperiment=/^scp\.nmr\.Experiment\s*\(/.test(match[2]);
      if (method==='pk' ? /\.(?:fft|process)\s*\(/.test(match[2]) :
        /^scp\.(?:nmr\.)?read\s*\(/.test(match[2]) || (method==='fft' && isExperiment)) {
        input=match[1];
        experiment=isExperiment;
      }
    }
  }
  let output=options.output;
  for (let n=2;names.has(output) || output===input;n++) output=options.output+'_'+n;
  return {input,output,experiment};
}

// Accept integer products without evaluating or inserting user expressions.
function fftPoints(size) {
  const text=String(size).trim();
  const kilo=/^([1-9]\d{0,8})\s*[kK]$/.exec(text);
  const factors=kilo ? [kilo[1],'1024'] : text.split('*').map(part=>part.trim());
  let points=1;
  for (const factor of factors) {
    if (!/^[1-9]\d{0,8}$/.test(factor))
      throw Error('Enter 64K, 64 * 1024 or 65536, for example. Leave blank for the acquired length.');
    points*=Number(factor);
    if (points>999999999) throw Error('FFT size must be below 1 billion points.');
  }
  return points;
}

export function nmrCode(method,{input,output,size,phc0,phc1,experiment}) {
  if (!identifier(input) || !identifier(output) || input===output)
    throw Error('Use two different Python variable names.');
  if (method==='experiment') return output+' = scp.nmr.Experiment('+input+')\n'+output;
  let args='';
  if (method==='fft') {
    if (size!=null && String(size).trim()) args='size='+fftPoints(size);
    if (experiment) {
      method='process';
      args='apodization=None, phase=None'+(args?', '+args:'');
    }
  } else if (method==='pk') {
    if (![phc0,phc1].every(s=>/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(s) && Math.abs(Number(s))<=100000))
      throw Error('Enter both phase angles in degrees.');
    args='phc0='+Number(phc0)+', phc1='+Number(phc1);
  } else throw Error('Choose a method.');
  return output+' = '+input+'.'+method+'('+args+')\n'+output;
}
