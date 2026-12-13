const assert = require('node:assert/strict');
const test = require('node:test');
const vm = require('node:vm');
const {bindNotebook, readNotebook} = require('../editor-adapters/jupyterlab/live-notebook.cjs');

test('reads long unsaved sources and outputs beyond the notebook preview', () => {
  const origin = 'http://127.0.0.1:8888';
  const path = 'studies/trial/trial.ipynb';
  const source = 's'.repeat(11999) + '🧪 unsaved source';
  const output = 'o'.repeat(3999) + '🧪 remaining output';
  const cell = {
    id: 'cell', type: 'code', sharedModel: {getSource: () => source},
    outputs: {length: 6, get: () => ({toJSON: () => ({output_type: 'stream', text: output})})},
  };
  const panel = {
    context: {path, model: {dirty: true}},
    content: {model: {cells: {length: 1, get: () => cell}}},
  };
  const window = {crypto: require('node:crypto'), location: {origin}, jupyterapp: {shell: {widgets: () => [panel]}}};
  vm.runInNewContext(`(${bindNotebook.toString()})(panel, 'study-id', false)`, {window, panel});
  const read = detail => vm.runInNewContext(
    `(${readNotebook.toString()})(origin, path, 0, detail, 'study-id')`, {window, origin, path, detail});
  const preview = read(null);
  assert.equal(preview.dirty, true);
  assert.equal(preview.cells[0].outputs.length, 5);
  assert.equal(preview.cells[0].outputs_truncated, true);
  const rest = read({cell: 0, textOffset: preview.cells[0].source.next_text_offset});
  assert.equal(preview.cells[0].source.next_text_offset, 11999);
  assert.equal(rest.text, '🧪 unsaved source');
  assert.equal(read({cell: 0, textOffset: 12000}).text, '🧪 unsaved source');
  assert.equal(rest.next_text_offset, null);
  const sixthOutput = read({cell: 0, output: 5, textOffset: 0});
  assert.equal(sixthOutput.output_count, 6);
  assert.equal(sixthOutput.next_text_offset, 3999);
  assert.equal(read({cell: 0, output: 5, textOffset: sixthOutput.next_text_offset}).text, '🧪 remaining output');
  assert.equal(read({cell: 0, output: 6, textOffset: 0}).status, 'output_missing');
});

test('a replaced study cannot bind to the previous notebook widget', () => {
  const origin = 'http://127.0.0.1:8888';
  const path = 'studies/trial/trial.ipynb';
  let panel = {
    context: {path, model: {dirty: true}},
    content: {model: {cells: {length: 0}}},
  };
  const window = {crypto: require('node:crypto'), location: {origin}, jupyterapp: {shell: {widgets: () => [panel]}}};
  const bind = (studyId, alreadyOpen, initialStudyId) => vm.runInNewContext(
    `(${bindNotebook.toString()})(panel, studyId, alreadyOpen, initialStudyId)`,
    {window, panel, studyId, alreadyOpen, initialStudyId});
  const read = studyId => vm.runInNewContext(
    `(${readNotebook.toString()})(origin, path, 0, null, studyId)`, {window, origin, path, studyId});
  assert.equal(bind('new-id', true), false);
  assert.equal(bind('new-id', true, 'old-id'), false);
  assert.equal(bind('old-id', true, 'old-id'), true);
  assert.equal(bind('old-id', true), true);
  assert.equal(bind('new-id', true), false);
  assert.equal(read('new-id').status, 'notebook_unbound');
  panel = {...panel};
  assert.equal(bind('new-id', false), true);
  assert.equal(read('new-id').status, 'open');
});

test('live reads flag edits and later displays even when input counts are retained',()=>{
  const origin='http://127.0.0.1:8888',path='studies/x/x.ipynb';
  const cells=[1,2,3].map(n=>({type:'code',id:String(n),executionCount:n,sharedModel:{getSource:()=>'x'}}));
  const panel={context:{path,model:{}},content:{model:{cells:{length:3,get:i=>cells[i]}}}};
  const window={crypto:require('node:crypto'),location:{origin},jupyterapp:{shell:{widgets:()=>[panel]}},
    scpyDesktopNotebookStudies:new Map([[panel,'id']])};
  const read=()=>vm.runInNewContext(`(${readNotebook.toString()})(origin,path,0,null,'id')`,{window,path,origin});
  cells[1].isDirty=true;
  assert.deepEqual(Array.from(read().cells,c=>c.execution_record),['recorded','edited','rerun']);
  cells[1].isDirty=false;
  cells[1].executionCount=4;
  assert.equal(read().cells[2].execution_record,'rerun');
  cells[2].executionCount=5;
  assert.equal(read().cells[2].execution_record,'recorded');
});
