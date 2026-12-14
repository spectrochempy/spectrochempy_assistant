// Offline audit of local gallery notebooks. Never start a kernel or run notebook code.
import fs from 'node:fs';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {analyzedPaths} from '../bridge-frontend/notebook-workflow.js';

const files=process.argv.slice(2);
if (!files.length) throw Error('Provide local .ipynb files to check.');
const analyze=`
import json, sys
sys.path.insert(0,sys.argv[1])
from scpy_installer.notebook_analysis import analyze
for line in sys.stdin:
    print(json.dumps(analyze(json.loads(line))))
`;
const counts={notebooks:0,withFit:0,processing:0,plotsOnly:0,noPath:0,unlinkedFigures:0,figures:0};
for (let offset=0;offset<files.length;offset+=32) {
  const batch=files.slice(offset,offset+32).map(file=>{
    const nb=JSON.parse(fs.readFileSync(file,'utf8'));
    const cells=nb.cells.map((c,i)=>({id:c.id??String(i),type:c.cell_type,
      source:Array.isArray(c.source)?c.source.join(''):c.source,
      figures:(c.outputs||[]).filter(o=>o.data?.['image/png']).length}));
    return {file,cells};
  });
  const result=spawnSync(process.env.PYTHON || 'python',['-I','-B','-c',analyze,
    fileURLToPath(new URL('../src',import.meta.url))],{
    encoding:'utf8',maxBuffer:32*1024*1024,
    input:batch.map(({cells})=>JSON.stringify(cells.map(c=>c.type==='code'?c.source:''))).join('\n')
  });
  if (result.error || result.status) throw result.error || Error(result.stderr);
  const rows=result.stdout.trim().split('\n');
  for (const [i,{file,cells}] of batch.entries()) {
    const paths=analyzedPaths(cells,JSON.parse(rows[i]));
    const linked=new Set(paths.flatMap(path=>path.steps.flatMap(step=>step.ids)));
    const category=!paths.length?'noPath':paths.some(p=>p.fits)?'withFit':
      paths.every(p=>p.title==='Visualization')?'plotsOnly':'processing';
    counts.notebooks++;
    counts[category]++;
    const missed=[];
    for (const [j,cell] of cells.entries()) {
      counts.figures+=cell.figures;
      if (cell.figures && !linked.has(cell.id)) {
        counts.unlinkedFigures+=cell.figures;
        missed.push(j+1);
      }
    }
    console.log(JSON.stringify({file,category,paths:paths.length,unlinkedFigureCells:missed}));
  }
}
console.error(JSON.stringify(counts));
