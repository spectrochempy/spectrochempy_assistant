import test from 'node:test';
import assert from 'node:assert/strict';
import {csvRecordedShape,stepLocations,stepFacts,lastDisplay} from '../step-context.js';

test('CSV shape requires an output from the recorded execution of the same cell',()=>{
  const output={type:'execute_result',data:{'text/plain':'NDDataset: [float64] unitless (shape: (y:1, x:24))'},
    toJSON:()=>({execution_count:2})};
  const model={executionCount:2,outputs:{length:1,get:()=>output}};
  assert.deepEqual(csvRecordedShape(model),[1,24]);
  assert.equal(csvRecordedShape({...model,executionCount:4}),undefined);
  assert.equal(csvRecordedShape({...model,isDirty:true}),undefined);
  assert.equal(csvRecordedShape({...model,outputs:{length:1,get:()=>({...output,toJSON:undefined})}}),undefined);
});


test('prefer the first linked code cell, ignore duplicate ids and fenced headings',()=>{
  const locate=stepLocations([
    {type:'markdown',source:'# 4 · Kinetics\n~~~\n# example\n~~~',id:'md'},
    {type:'code',id:'c'}, {type:'code',id:'dup'}, {type:'code',id:'dup'}
  ]);
  assert.equal(locate(['md','dup','c']).index,1);
  assert.equal(locate(['c']).section,'Kinetics');
  assert.equal(locate(['md']).index,0);
  assert.equal(locate(['dup','gone']),undefined);
});

test('recorded shape, result and numeric Meta fields stay separate from code',()=>{
  const model=data=>({outputs:{length:1,get:()=>({type:'execute_result',data})}});
  assert.deepEqual(lastDisplay(model({'text/plain':'NDDataset: [float64] unitless (shape: (y:68, x:3))'})),['68 × 3']);
  assert.deepEqual(lastDisplay(model({'text/plain':'AnalysisResult\n  outputs:\n      C (68, 3)'})),['C 68 × 3']);
  const field=value=>"<div class='meta-name'>rate</div><div>:</div><div class='meta-value'>"+value+"</div>";
  assert.deepEqual(lastDisplay(model({'text/plain':'<spectrochempy.utils.meta.Meta at 0x123>',
    'text/html':field('0.12345678')+field('<img>')})),['rate = 0.123457']);
  assert.deepEqual(stepFacts([{name:'m.fit',arguments:'X, C.copy()'}]),[['Fit','m.fit(X, C.copy())']]);
});

test('keep numeric summaries attached to the correct trial or omit ambiguous groups',()=>{
  const group=(name,value)=>"<details><summary>"+name+"</summary><div class='meta-name'>error</div><div>:</div><div class='meta-value'>"+value+"</div></details>";
  const display=html=>lastDisplay({outputs:{length:1,get:()=>({type:'execute_result',data:{
    'text/plain':'<spectrochempy.utils.meta.Meta at 0x123>', 'text/html':html}})}});
  assert.deepEqual(display(group('first',0.2)+group('control',0.6)),['first — error = 0.2','control — error = 0.6']);
  assert.deepEqual(display('<details>'+group('first',0.2)+'</details>'),[]);
});

import {diagnostics,plotTitle,resultLines,stepLetter} from '../step-context.js';

test('workflow letters and UTF-8 byte positions for plain plot titles',()=>{
  assert.deepEqual([1,26,27,52,53].map(stepLetter),['A','Z','AA','AZ','BA']);
  const prefix='é.plot(title=',title='"Profils par EFA"';
  const start=Buffer.byteLength(prefix);
  assert.equal(plotTitle({title_span:[1,start,start+title.length]},prefix+title+')'),'Profils par EFA');
  assert.equal(plotTitle({},'plot(title=secret)'),'');
});

test('read only unambiguous scalar MCRALS diagnostics from recorded outputs',()=>{
  const field=(k,v)=>'<div class="attr-name">'+k+'</div><div>:</div><div class="attr-value">'+v+'</div>';
  const data={'text/plain':'AnalysisResult\n  estimator: MCRALS\n','text/html':field('converged','False')+
    field('svd_reconstruction_error','1')+field('reconstruction_error','0.005')};
  const model={outputs:{length:1,get:()=>({type:'execute_result',data})}};
  assert.deepEqual(diagnostics(model),{converged:false,reconstruction_error:0.005});
  assert.deepEqual(resultLines(model,'fit.result'),['ALS convergence · Not reached']);
  data['text/html']+=field('converged','True');
  assert.deepEqual(diagnostics(model),{});
});

import {fftHelp} from '../fft-help.js';

test('NMR FFT help separates recorded sizes, source slices and nearby grid mentions',()=>{
  const cells=[{id:'a',type:'code',source:'fid = scp.nmr.read("data")\nfid'},
    {id:'m',type:'markdown',source:'Une grille de 32 768 points.'},{id:'b',type:'code'}];
  const reader={index:0,nmr:true,reader:'fid',details:[{name:'scp.nmr.read',output:'fid',start:1,end:1}]};
  const op={index:2,parents:[0],fft_input:{source:'fid',output:'s',limit:8192}};
  const scan={cells,evidence:new Map([['a','Run recorded'],['b','Run recorded']]),analysis:{operations:[reader,op]}};
  const models={get:i=>({outputs:{length:1,get:()=>({type:'execute_result',data:{
    'text/plain':'NDDataset: [complex128] count (size: '+(i?8192:12466)+')'}})}})};
  const help=()=>fftHelp(scan,2,models);
  assert.equal(help().input-help().selected,4274);
  assert.equal(help().result,8192);
  assert.equal(help().target,32768);
  scan.evidence.set('b','Edited');
  assert.equal(help().result,null);
  cells[1].source='grid of 4096 points or grid of 8192 points';
  assert.equal(help().target,null);
  scan.evidence.set('a','No run recorded');
  assert.equal(help().selected,null);
  reader.nmr=false;
  assert.equal(help(),null);
});

import {failedNames} from '../step-context.js';

test('a traceback identifies a single failed assignment without reading the kernel',()=>{
  const rows=[[1,1,['taille']],[2,3,['spectre']]];
  const traceback=['ValueError', 'Cell \x1b[32mIn[7], line 2\x1b[39m\n...', 'Cell In[1], line 1'];
  const model={executionCount:7,outputs:{length:1,get:()=>({type:'error',toJSON:()=>({traceback})})}};
  assert.deepEqual(failedNames(model,rows),['spectre']);
  assert.deepEqual(failedNames(model,[...rows,[2,2,['other']]]),[]);
  assert.deepEqual(failedNames({...model,isDirty:true},rows),[]);
  assert.deepEqual(failedNames({...model,executionCount:8},rows),[]);
  assert.deepEqual(failedNames({...model,outputs:{length:0}},rows),[]);
});

import {cellMessages} from '../step-context.js';
test('only explicit warning records and the short exception are surfaced',()=>{
  const stream=(text,name='stderr')=>({type:'stream',toJSON:()=>({name,text})});
  const outputs=[stream('UserWarning: ignored','stdout'),stream('working…\n'),
    stream('/tmp/test.py:7: UserWarning: check units\n  warnings.warn(msg)\nUserWarning: check units'),
    stream('WARNING | check axes'),{type:'error',toJSON:()=>({ename:'ValueError',evalue:'negative dimensions',traceback:['private']})}];
  const model={outputs:{length:outputs.length,get:i=>outputs[i]}};
  assert.deepEqual(cellMessages(model),{error:'ValueError · negative dimensions',warnings:['UserWarning · check units','check axes']});
  assert.deepEqual(cellMessages({...model,isDirty:true}),{error:'',warnings:[]});
});

import {shortTransform} from '../fft-help.js';

test('a recorded Core error supplies lengths even without a recognized notebook pattern',()=>{
  const diagnostic="Requested FFT size (8192) is smaller than the input length (12466 points) on dimension 'x'. Use size >= 12466 or explicitly slice the input first.";
  const model={outputs:{length:1,get:()=>({type:'error',toJSON:()=>({ename:'ValueError',evalue:diagnostic})})}};
  const {error}=cellMessages(model);
  assert.deepEqual(shortTransform(error),{operation:'FFT',requested:8192,available:12466,dimension:'x'});
  assert.equal(shortTransform(error.replace('FFT','zero-fill')).operation,'zero-fill');
  assert.equal(shortTransform(error.replace('>= 12466','>= 2048')),null);
  assert.equal(shortTransform(error.replace('8192','32768')),null);
  assert.equal(shortTransform('ValueError · negative dimensions are not allowed'),null);
  assert.equal(shortTransform(cellMessages({...model,isDirty:true}).error),null);
});

import {curveWarning} from '../step-context.js';

test('plot comparison uses UTF-8 label positions and a fallback for multiline labels',()=>{
  const source='_ = scp.plot_multiple([phase_5.real,phase_5.real], labels=["5°","10°"])';
  const warning={reference:'phase_5.real',positions:[1,2],spans:[[1,59,64],[1,65,71]]};
  assert.equal(curveWarning(warning,source),'Curves 1 (“5°”) and 2 (“10°”) both use phase_5.real but have different labels.');
  assert.match(curveWarning({...warning,spans:[null,null]},source),/Curves 1 and 2 both use phase_5.real/);
});

import {zoomCalls} from '../fft-help.js';

test('zoom hints follow an NMR spectrum through phase corrections, not unrelated plots or FIDs',()=>{
  const plot={zoom_reference:'phase_5.real'};
  const ops=[{index:1,nmr:true,details:[plot]},{index:2,parents:[1],calls:['fft']},
    {index:3,parents:[2],calls:['pk']},{index:4,parents:[3],details:[plot]},
    {index:5,details:[plot]}];
  assert.deepEqual(zoomCalls(ops,1),[]);
  assert.deepEqual(zoomCalls(ops,4),[plot]);
  assert.deepEqual(zoomCalls(ops,5),[]);
});
