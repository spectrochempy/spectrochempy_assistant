import {test} from 'node:test';
import assert from 'node:assert/strict';
import {astraMapping,compareTrials,validDecisions,latestDecisions,chosenTrial,decisionNote} from '../trial-comparison.js';
import {appendTrialNote} from '../trial-notes.js';

function study() {
  const datasets = {};
  const trials = ['a','b'].map((id,i)=>{
    const key = id + '/Y';
    datasets[key] = {variable:'Y',shape:[23,1],units:'%'};
    return {id,label:'PLS '+id,sha256:id.repeat(64),inputs:{X:'data'},outputs:{[key]:id.repeat(64)},
      saved:'2026-01-01',workflow:{id:'pls',title:'PLS',step:'Predict',target:'predict'},
      spectrochempy:'1.5',parameters:(i+2)+' components',diagnostics:'RMSEP '+(i+1)};
  });
  return {datasets,trials};
}

test('PLS warns on different test sets, without treating reported metrics as a ranking',()=>{
  const index=study();
  index.trials[1].inputs={other:'different'};
  const {rows,warnings}=compareTrials(index,...index.trials);
  assert.ok(warnings.some(text=>text.includes('data split')));
  assert.ok(warnings.some(text=>text.includes('manually')));
  assert.equal(rows.find(r=>r.label==='Reported diagnostics').different,true);
  assert.equal(rows.find(r=>r.label==='Results').different,false);
});

test('phase variants with identical shapes are distinguished by full hashes and parameters',()=>{
  const index=study();
  for (const [i,t] of index.trials.entries()) {
    t.workflow={id:'nmr',title:'Phase',target:'phase',step:'Phase'};
    t.parameters=(5+i*5)+'°';
    t.outputs[t.id+'/Y']='a'.repeat(63)+t.id;
    t.restored_inputs={Y:{X:'data'}};
    delete t.diagnostics;
  }
  const {rows,warnings}=compareTrials(index,...index.trials);
  assert.deepEqual(warnings,[]);
  assert.equal(rows.find(r=>r.label==='Parameters').different,true);
  assert.equal(rows.find(r=>r.label==='Output fingerprints').different,true);
  assert.deepEqual(rows.find(r=>r.label==='Reported diagnostics').values,['Not recorded','Not recorded']);
});

test('absent inputs and workflow are unknown, version mismatches remain visible',()=>{
  const index=study();
  index.trials[0].inputs={};
  delete index.trials[1].workflow;
  index.trials[1].spectrochempy='1.4';
  const {warnings}=compareTrials(index,...index.trials);
  for (const word of ['Missing','incomplete','versions']) assert.ok(warnings.some(s=>s.includes(word)));
});

test('journal preserves each revision once and graph uses only the latest selection',()=>{
  const index=study();
  const id='decision_'+'1'.repeat(32);
  const evidence=Object.fromEntries(index.trials.map((t,i)=>['option_'+(i+1),
    {trial_id:t.id,archive_sha256:t.sha256,inputs:t.inputs,outputs:t.outputs}]));
  const first={id,revision:1,label:'Rank',options:{option_1:{label:'Two'},option_2:{label:'Three'}},
    evidence,selection:{decision_id:id,option_id:'option_1'},author:'A',scope:'Test',
    status:'provisional',saved:'2026-01-01',justification:'First choice\n# literal',checks:'Repeat'};
  const second={...first,revision:2,status:'confirmed',selection:{decision_id:id,option_id:'option_2'}};
  index.decisions=[first,second];
  assert.ok(validDecisions(index));
  assert.deepEqual(latestDecisions(index).map(chosenTrial),['b']);
  const mapped = astraMapping(second);
  assert.deepEqual(mapped.decisions,{[id]:{label:'Rank',options:first.options}});
  assert.deepEqual(mapped.selection,{[id]:'option_2'});
  assert.deepEqual(astraMapping(first).selection,{[id]:'option_1'});
  assert.ok(!JSON.stringify(mapped).includes('First choice'));
  assert.ok(decisionNote(second,'fr').includes('Three · confirmée'));
  let text='Draft';
  const model={getSource:()=>text,updateSource:(a,b,s)=>{text+=s;}};
  for (const d of index.decisions) {
    assert.ok(appendTrialNote(model,d,'en',true));
    assert.ok(!appendTrialNote(model,d,'en',true));
  }
  assert.ok(text.startsWith('Draft'));
  assert.ok(text.includes('    # literal'));
  assert.equal(text.match(/scpy-decision:/g).length,2);
  index.decisions=[second];
  assert.ok(!validDecisions(index));
  index.decisions=[first];
  index.trials[0].outputs={changed:'new'};
  assert.ok(!validDecisions(index));
});

test('the same position in two custom methods can describe different work',()=>{
  const index=study();
  for (const [i,t] of index.trials.entries()) {
    t.workflow={id:'custom',title:'Custom',target:'step-0',step:['Plot baseline','Normalize'][i]};
    t.restored_inputs={Y:{X:'data'}};
  }
  assert.ok(compareTrials(index,...index.trials).warnings.some(w=>w.includes('Different workflow steps')));
  index.trials[1].workflow.step='Plot baseline';
  assert.deepEqual(compareTrials(index,...index.trials).warnings,[]);
});
