import assert from 'node:assert/strict';
import { test } from 'node:test';
import { notebookRelayUrl } from '../notebook-relay-url.js';

const page = new URL('http://127.0.0.1:8888/local/lab?token=example');

test('notebook sharing uses the Lab page origin and honors its base path', () => {
  const url = notebookRelayUrl(page, '/local/', 'studies/a b/notes.ipynb');
  assert.equal(url.origin, 'ws://127.0.0.1:8888');
  assert.equal(url.pathname, '/local/scpy-assistant/agent-notebook');
  assert.deepEqual([...url.searchParams], [['notebook', 'studies/a b/notes.ipynb']]);
});

test('notebook sharing rejects a different server origin before opening the relay', () => {
  assert.throws(() => notebookRelayUrl(page, 'http://127.0.0.1:9999/', 'example.ipynb'), /page origin/);
});
