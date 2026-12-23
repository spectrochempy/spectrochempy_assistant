const assert = require('node:assert/strict');
const {test} = require('node:test');
const {notebookActions, notebookRequest} = require('../editor-adapters/jupyterlab/notebook-actions.cjs');
const {coordinateNotebookSaves} = require('../editor-adapters/jupyterlab/live-notebook.cjs');

function fixture() {
  const current = {revision: 'initial', attempts: new Map()};
  let revision = 0;
  let executions = 0;
  const changed = () => {current.revision = String(++revision);};
  const cell = {
    id: 'existing', type: 'code', metadata: {keep: true},
    sharedModel: {getSource: () => 'code', setSource: changed},
    outputs: {length: 1, get: () => ({toJSON: () => ({data: {'image/png': 'iVBORw0KGgo='}})})},
  };
  const rows = [cell];
  let reply;
  const execution = new Promise(resolve => {reply = resolve;});
  const widget = {model: cell, constructor: {execute() {executions++; return execution;}}};
  const sharedModel = {
    insertCell(index, {cell_type: type, source}) {
      rows.splice(index, 0, {id: 'inserted', type, source});
      changed();
      return {getId: () => 'inserted'};
    },
    deleteCell(index) {rows.splice(index, 1); changed();},
  };
  const cells = {get length() {return rows.length;}, get(index) {return rows[index];}};
  const kernel = {id: 'kernel', status: 'idle'};
  const panel = {
    content: {model: {cells, sharedModel}, widgets: [widget]},
    sessionContext: {session: {kernel}},
    context: {path: 'study.ipynb', model: {dirty: true}, get contentsModel() {return {hash: 'original'};},
      async save() {await this._maybeSave({type: 'notebook'}); this.model.dirty = false;},
      async _maybeSave(options) {return lab.serviceManager.contents.save(this.path, options);}},
  };
  const disk = {
    get: async () => ({hash: 'original', hash_algorithm: 'sha256'}),
    save: async () => ({hash: 'original', hash_algorithm: 'sha256'}),
    guard: async () => {
      const current = await disk.get();
      if (current.hash !== 'original') throw Object.assign(new Error('Conflict'), {scpySaveStatus: 'disk_conflict'});
      return disk.save();
    },
  };
  const lab = {commands: {hasCommand: () => true, execute: (...args) => disk.guard(...args)},
    serviceManager: {contents: {get: (...args) => disk.get(...args), save: (...args) => disk.save(...args)}}};
  const saves = coordinateNotebookSaves(panel.context);
  const call = (action, args) => notebookActions(lab, panel, action, args, current, text => ({text}), saves);
  return {call, current, rows, cell, kernel, panel, lab, disk, changed, reply, executions: () => executions};
}

test('stable anchors and revisions prevent conflicting edits and require a deletion confirmation', () => {
  const {call, rows, cell} = fixture();
  const insert = {position: 'before', cell_id: cell.id, anchor_id: cell.id, cell_type: 'markdown',
    source: 'Notes', expected_revision: 'initial'};
  const inserted = call('insert_cell', insert);
  assert.equal(inserted.cell_id, 'inserted');
  assert.equal(call('insert_cell', insert).status, 'revision_conflict');
  const update = call('update_cell', {cell_id: cell.id, expected_revision: inserted.revision, source: 'Updated'});
  assert.equal(update.outputs_may_be_stale, true);
  assert.deepEqual(cell.metadata, {keep: true});
  const deletion = {cell_id: inserted.cell_id, expected_revision: update.revision};
  assert.equal(call('delete_cell', deletion).status, 'confirmation_required');
  assert.equal(call('delete_cell', {...deletion, confirm: true}).status, 'ok');
  assert.deepEqual(rows, [cell]);
});

test('same attempt never submits work twice, even on a concurrent retry with an old revision', async () => {
  const {call, cell, changed, reply, executions} = fixture();
  const request = {cell_id: cell.id, expected_revision: 'initial', attempt_id: 'one'};
  const pending = call('execute_cell', request);
  changed();
  assert.equal(call('execute_cell', request).status, 'unknown');
  assert.equal(call('execute_cell', {...request, cell_id: 'other'}).status, 'attempt_conflict');
  reply({content: {status: 'error', ename: 'KeyboardInterrupt'}});
  assert.equal((await pending).status, 'interrupted');
  assert.equal(call('execute_cell', request).status, 'interrupted');
  assert.equal(executions(), 1);
});

test('disk and live conflicts keep the native save path from running', async () => {
  const {call, panel, disk, changed} = fixture();
  const request = {expected_revision: 'initial'};
  disk.get = async () => ({hash: 'other'});
  assert.equal((await call('save_notebook', request)).status, 'disk_conflict');
  assert.equal(panel.context.model.dirty, true);
  disk.get = async () => {changed(); return {hash: 'original', hash_algorithm: 'sha256'};};
  assert.equal((await call('save_notebook', request)).status, 'revision_conflict');
  disk.get = async () => ({hash: 'original', hash_algorithm: 'sha256'});
  const saved = await call('save_notebook', {expected_revision: '1'});
  assert.equal(saved.includes_unsaved_edits, true);
  assert.equal(saved.dirty, false);
});

test('only bounded static PNG output is returned', () => {
  const {call, cell} = fixture();
  const request = {cell_id: cell.id, output: 0, text_offset: 0};
  assert.equal(call('get_cell_outputs', request).png, 'iVBORw0KGgo=');
  cell.outputs.get = () => ({toJSON: () => ({data: {'image/png': 'iVBORw0KGgo' + 'a'.repeat(960000),
    'text/html': '<b>hidden</b>', 'text/plain': 'visible'}})});
  const clipped = call('get_cell_outputs', request);
  assert.equal(clipped.png_omitted, true);
  assert.equal(clipped.text, 'visible');
  assert.equal(clipped.png, null);
});

test('request validation rejects oversized sources, invalid positions and missing execution IDs', () => {
  const args = {cell_type: 'code', position: 'before', expected_revision: 'one'};
  assert.throws(() => notebookRequest('insert_cell', args), /anchor/);
  assert.throws(() => notebookRequest('insert_cell', {...args, anchor_id: 'a', source: 'x'.repeat(48001)}), /source/);
  assert.throws(() => notebookRequest('execute_cell', {...args, cell_id: 'a'}), /attempt/);
});


test('native saves wait for MCP preflight and take their own fresh snapshot', async () => {
  const {call, panel, disk} = fixture();
  let resolveDisk;
  disk.get = () => new Promise(resolve => {resolveDisk = resolve;});
  const agent = call('save_notebook', {expected_revision: 'initial'});
  const native = panel.context.save();
  assert.equal((await call('save_notebook', {expected_revision: 'initial'})).status, 'document_busy');
  assert.equal(panel.context.model.dirty, true);
  disk.get = async () => ({hash: 'original', hash_algorithm: 'sha256'});
  resolveDisk({hash: 'original', hash_algorithm: 'sha256'});
  assert.equal((await agent).status, 'ok');
  await native;
  assert.equal(panel.context.model.dirty, false);
});


test('a removed file is never recreated by the native save fallback', async () => {
  const {call, panel, disk} = fixture();
  let requests = 0;
  disk.get = async () => {
    if (++requests === 1) return {hash: 'original', hash_algorithm: 'sha256'};
    throw Object.assign(new Error('Missing notebook'), {response: {status: 404}});
  };
  assert.equal((await call('save_notebook', {expected_revision: 'initial'})).status, 'disk_conflict');
  assert.equal(panel.context.model.dirty, true);
});

test('a late conflict aborts before the native conflict dialog or write', async () => {
  const {call, panel, disk} = fixture();
  let requests = 0;
  disk.get = async () => ({hash: ++requests === 1 ? 'original' : 'different', hash_algorithm: 'sha256'});
  disk.save = () => assert.fail('a conflicting snapshot reached the native write');
  assert.equal((await call('save_notebook', {expected_revision: 'initial'})).status, 'disk_conflict');
  assert.equal(panel.context.model.dirty, true);
});

test('renaming during the initial disk check cannot save the new path', async () => {
  const {call, panel, disk} = fixture();
  disk.get = async () => {
    panel.context.path = 'renamed.ipynb';
    return {hash: 'original', hash_algorithm: 'sha256'};
  };
  disk.save = () => assert.fail('the renamed notebook must not be written');
  assert.equal((await call('save_notebook', {expected_revision: 'initial'})).status, 'revision_conflict');
  assert.equal(panel.context.model.dirty, true);
});

test('a different context can complete Save As while the MCP operation rejects the replacement', async () => {
  const {call, panel, disk, lab} = fixture();
  let resolveGuard;
  disk.guard = () => new Promise(resolve => {resolveGuard = resolve;});
  let written;
  disk.save = (_path, model) => {written = model;};
  const guarded = call('save_notebook', {expected_revision: 'initial'});
  await new Promise(resolve => setImmediate(resolve));
  await lab.serviceManager.contents.save('study.ipynb', {source: 'native replacement'});
  resolveGuard(Promise.reject(Object.assign(new Error('Conflict'), {scpySaveStatus: 'disk_conflict'})));
  assert.equal((await guarded).status, 'disk_conflict');
  assert.equal(panel.context.model.dirty, true);
  assert.deepEqual(written, {source: 'native replacement'});
});

test('withdrawn browser authorization stops a pending save before the disk write', async () => {
  const {call, panel, disk} = fixture();
  let resolveDisk;
  let authorized = true;
  disk.get = () => new Promise(resolve => {resolveDisk = resolve;});
  disk.guard = () => assert.fail('revoked save reached the guarded write');
  const pending = call('save_notebook', {expected_revision:'initial', authorizeSave:async()=>authorized});
  await new Promise(resolve => setImmediate(resolve));
  authorized = false;
  disk.get = async () => ({hash:'original', hash_algorithm:'sha256'});
  resolveDisk({hash:'original', hash_algorithm:'sha256'});
  assert.equal((await pending).status, 'cancelled');
  assert.equal(panel.context.model.dirty, true);
});

test('API lookup embeds only validated public names in its fixed expression', () => {
  const lookup = notebookRequest('lookup_api', {target: 'scp.fft', parameter: 'size'});
  assert.match(lookup.kernelExpression, /scpy_installer_save_bridge\.api_lookup/);
  assert.match(lookup.kernelExpression, /target="scp\.fft"/);
  assert.match(lookup.kernelExpression, /prefix=None, parameter="size"/);
  assert.equal(lookup.parameter, 'size');
  const members = notebookRequest('lookup_api', {target: 'scp.nmr', members: ''});
  assert.match(members.kernelExpression, /prefix="", parameter=None/);
  assert.match(notebookRequest('lookup_api', {target: 'dataset.fft'}).kernelExpression, /target="dataset\.fft"/);
  for (const request of [
    {target: 'scp.__class__'}, {target: '1numpy.fft'}, {target: 'scp.fft; import os'},
    {target: 'scp.' + 'a'.repeat(157)},
    {target: 'scp.fft', parameter: 'a b'}, {target: 'scp.fft', members: 'a b'},
    {target: 'scp.fft', members: 'si', parameter: 'size'},
  ]) assert.throws(() => notebookRequest('lookup_api', request));
});

test('API lookup runs one silent expression and returns only its JSON payload', async () => {
  const {call, kernel} = fixture();
  let request;
  kernel.requestExecute = input => {
    request = input;
    return {done: Promise.resolve({content: {user_expressions: {lookup: {
      status: 'ok', data: {'application/json': {status: 'found', entries: [{symbol: 'scp.PCA'}]}},
    }}}})};
  };
  const args = notebookRequest('lookup_api', {target: 'scp.PCA'});
  const result = await call('lookup_api', args);
  assert.equal(result.status, 'ok');
  assert.deepEqual(result.lookup, {status: 'found', entries: [{symbol: 'scp.PCA'}]});
  assert.equal(request.code, '');
  assert.equal(request.silent, true);
  assert.equal(request.store_history, false);
  assert.deepEqual(Object.keys(request.user_expressions), ['lookup']);
});
