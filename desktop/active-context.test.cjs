const assert = require('node:assert/strict');
const {test} = require('node:test');
const vm = require('node:vm');
const {activeContext} = require('./active-context.cjs');

const origin = 'http://localhost:8877';
const study = {folder: 'studies/example-ftir-study', study_id: 'ftir', title: 'Example FTIR study',
  notebook: 'studies/example-ftir-study/example.ipynb'};
const saved = {study: study.folder, study_id: 'ftir', notebook: study.notebook,
  focus: {guide_id: 'general-pca', target: 'pca-fit'}, context_revision: 3, workflow: ['private']};

async function fixture() {
  const {studySelection} = await import('../bridge-frontend/study-selection.js');
  const model = {id: 'last', type: 'markdown', source: 'private'};
  const widget = {content: {model: {cells: {}}, activeCell: {model}, activeCellIndex: 4}};
  const state = {study, widget, path: study.notebook, bound: 'ftir', active: true};
  const commands = {
    hasCommand: id => id === 'scpy-assistant:study-selection',
    execute: () => studySelection(state.study, state.widget, state.path, state.bound)
  };
  const window = {location: {origin}, jupyterapp: {commands}};
  const contents = {executeJavaScript: script => vm.runInNewContext(script, {window})};
  const read = metadata => activeContext(contents, origin, () => state.active, metadata);
  return {state, model, read, window};
}

test('FTIR selection exposes cell coordinates and saved focus only', async () => {
  const {read} = await fixture();
  const result = await read(async (action, args) => {
    assert.equal(action, 'agent-context');
    assert.deepEqual(args, ['--study', study.folder, '--study-id', 'ftir']);
    return saved;
  });
  assert.deepEqual(result, {status: 'selected', study: study.folder, title: study.title, study_id: 'ftir',
    notebook: study.notebook, active_notebook: study.notebook,
    active_cell: {id: 'last', type: 'markdown', index: 4}, focus: saved.focus, context_revision: 3});
});

test('missing selection, conflicting tab or identity, older panel and foreign origin', async () => {
  const {state, read, window} = await fixture();
  let calls = 0;
  const check = async status => assert.deepEqual(await read(() => { calls++; }), {status});
  state.bound = 'other';
  await check('ambiguous');
  state.bound = null;
  state.path = 'studies/other/other.ipynb';
  await check('ambiguous');
  state.study = null;
  await check('none');
  window.jupyterapp = null;
  await check('unsupported');
  window.location.origin = 'https://example.org';
  await check('unavailable');
  assert.equal(calls, 0);
});

test('changes during lookup never return a stale target', async () => {
  const {state, model, read} = await fixture();
  assert.deepEqual(await read(() => ({...saved, study_id: 'replaced'})), {status: 'changed'});
  assert.deepEqual(await read(() => { model.id = 'next'; return saved; }), {status: 'changed'});
  assert.deepEqual(await read(() => { state.path = 'studies/b/b.ipynb'; return saved; }), {status: 'changed'});
  state.path = study.notebook;
  assert.deepEqual(await read(() => { state.active = false; return saved; }), {status: 'changed'});
});

test('study notes do not imply an active notebook or cell', async () => {
  const {state, read} = await fixture();
  state.widget = {};
  state.path = study.folder + '/notes.md';
  const result = await read(() => ({...saved, focus: null}));
  assert.equal(result.status, 'selected');
  assert.equal(result.active_notebook, null);
  assert.equal(result.active_cell, null);
  assert.equal(result.focus, null);
});
