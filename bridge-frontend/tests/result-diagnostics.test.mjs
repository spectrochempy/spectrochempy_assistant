import {test} from 'node:test';
import assert from 'node:assert/strict';
import {resultSummary,selectedDiagnostics} from '../result-diagnostics.js';
import {compareTrials} from '../trial-comparison.js';
import {trialNote} from '../trial-notes.js';

const item = {source:'validation',variable:'pred',method:'Regression evaluation',roles:['predictions'],
  metrics:{rmsep:{value:[0,null,0.3],units:'mg'},r2:{value:[1,null,-0.5]}}};
const trial = {id:'a',label:'PLS',inputs:{},outputs:{},diagnostics:'Unusual spectrum',
  result_diagnostics:[item]};

test('matched values keep units and undefined targets and stay separate from declarations',()=>{
  const text=resultSummary(trial);
  assert.match(text,/RMSEP · 0, undefined, 0.3 mg/);
  assert.match(text,/R² · 1, undefined, -0.5/);
  assert.equal(resultSummary({}), '');
  const notes=trialNote(trial,'fr');
  assert.match(notes,/Diagnostics associés/);
  assert.match(notes,/Diagnostics déclarés/);
  assert.ok(notes.includes('Unusual spectrum'));
  const {rows,warnings}=compareTrials({},trial,{...trial,id:'b',result_diagnostics:undefined});
  assert.equal(rows.find(r=>r.label==='Matched diagnostics').different,true);
  assert.ok(warnings.some(w=>w.includes('targets')));
});

test('only checked matches for visible selected variables reach the kernel',()=>{
  const row=(token,checked,hidden)=>({item:{token},box:{checked},label:{hidden}});
  assert.deepEqual(selectedDiagnostics([row('a',true,false),row('b',false,false),row('c',true,true)]),['a']);
});

test('compare one source per trial by metric and preserve sub-rounding differences',()=>{
  const example=value=>({...trial,result_diagnostics:[{...item,metrics:{rmsep:{value},r2:{value:0.812345678}}}]});
  const {rows}=compareTrials({},example(0.12345671),example(0.12345672));
  assert.deepEqual(rows.find(r=>r.label==='RMSEP').values,['0.12345671','0.12345672']);
  assert.deepEqual(rows.find(r=>r.label==='R²').values,['0.812346','0.812346']);
  assert.ok(trialNote(example(0.12345671),'en').includes('0.12345671'));
});

test('phase constants with identical magnitudes retain distinct units',()=>{
  const phase=units=>({...trial,result_diagnostics:[{...item,method:'phase',
    metrics:{exptc:{value:0.001,units}}}]});
  const {rows}=compareTrials({},phase('1/Hz'),phase('1/kHz'));
  const row=rows.find(r=>r.label==='Exponential time constant');
  assert.equal(row.different,true);
  assert.deepEqual(row.values,['0.001 1/Hz','0.001 1/kHz']);
});

test('a large change in one target cannot mask a small change in another',()=>{
  const example=value=>({...trial,result_diagnostics:[{...item,metrics:{rmsep:{value,units:'mg'}}}]});
  const {rows}=compareTrials({},example([0.12345671,1]),example([0.12345672,2]));
  assert.deepEqual(rows.find(r=>r.label==='RMSEP').values,['0.12345671, 1 mg','0.12345672, 2 mg']);
});
