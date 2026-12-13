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
