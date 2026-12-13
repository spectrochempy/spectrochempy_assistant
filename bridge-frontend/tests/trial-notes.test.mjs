import {test} from 'node:test';
import assert from 'node:assert/strict';
import {appendTrialNote,trialNote} from '../trial-notes.js';

const trial = {id:'123',saved:'2026-12-13T10:00:00Z',label:'MCR-ALS',workflow:{title:'MCR',step:'Fit'},
  inputs:{v001_D:'abc'},outputs:{'run_001/C':'def'},parameters:'3 components',
  observation:'À vérifier.\n# Not a heading',path:'results/project-123.pscp',sha256:'456',spectrochempy:'1.5'};

test('a reviewed entry appends once, preserving an unsaved draft and later edits',()=>{
  let content = 'Brouillon 🧪';
  const model = {getSource:()=>content,updateSource:(start,end,text)=>{
    assert.equal(start,content.length);
    assert.equal(end,start);
    content += text;
  }};
  assert.equal(appendTrialNote(model,trial,'fr'),true);
  assert.ok(content.startsWith('Brouillon 🧪\n\n### Essai'));
  assert.ok(content.includes('    À vérifier.\n    # Not a heading'));
  assert.ok(content.includes('Entrées déclarées'));
  const edited = content.replace('3 components','correction');
  content=edited;
  assert.equal(appendTrialNote(model,trial,'fr'),false);
  assert.equal(content,edited);
});

test('missing focus and undeclared inputs do not become claims in a trial',()=>{
  const text = trialNote({...trial,workflow:null,inputs:{}},'en');
  assert.ok(text.includes('Saved outputs'));
  assert.ok(text.includes('run_001/C'));
  assert.doesNotMatch(text,/Focus at save|Declared inputs|undefined/);
});

test('the journal distinguishes a researcher link from an inferred origin',()=>{
  const cell = {execution:7,id:'abc-123',sha256:'f'.repeat(64)};
  const linked = {...trial,notebook:'study.ipynb',cell};
  assert.match(trialNote(linked,'fr'),/Cellule associée par le chercheur/);
  assert.ok(trialNote(linked,'en').includes('study.ipynb · [7] · abc-123'));
  assert.ok(trialNote(linked,'en').includes(cell.sha256));
  assert.doesNotMatch(trialNote(trial,'en'),/Cell linked/);
});

test('paths label each result and record a shared source revision only once',()=>{
  const ref = n => ({id:'cell-'+n,execution:n,sha256:String(n).repeat(64)});
  const linked = {...trial,notebook:'study.ipynb',cell_paths:{C:[ref(1),ref(3)],St:[ref(1),ref(4)]}};
  const text = trialNote(linked,'fr');
  assert.ok(text.includes('C · [1] → [3]'));
  assert.ok(text.includes('St · [1] → [4]'));
  assert.equal(text.split('cell-1').length,2);
});

test('the journal identifies the originating trial only for restored inputs',()=>{
  const parent='a'.repeat(32);
  const record={...trial,restored_inputs:{C:{v001_D:'abc'}},parent_trials:{v001_D:parent}};
  assert.ok(trialNote(record,'fr').includes('v001_D → C · essai '+parent));
  assert.ok(trialNote(record,'en').includes('v001_D → C · trial '+parent));
  assert.doesNotMatch(trialNote(trial,'en'),/Confirmed restored inputs/);
});
