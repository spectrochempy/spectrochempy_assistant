import {ServerConnection} from '@jupyterlab/services';
import {ChatCheckpointRegistry} from './chat-checkpoint';

// Only unsent inputs and the user's picker settings cross the restart.
// Never serialize the chat history, Yjs state or ACP session metadata.
const checkpoints = new ChatCheckpointRegistry();
const receipt = new URL(window.location.href).searchParams.get('scpy-restart');
let recovered;
let finished;
export function registerChatCheckpoint(...args) {
  checkpoints.register(...args);
}
export async function checkpointInputs(settings) {
  return checkpoints.snapshot(await loadRestartInputs(settings));
}
const endpoint = settings => settings.baseUrl.replace(/\/$/, '') + '/scpy-installer-save/checkpoint/' + encodeURIComponent(receipt);
async function finish(settings) {
  if (!finished) finished = (async () => {
    const response = await ServerConnection.makeRequest(endpoint(settings), {method:'POST'}, settings);
    if (!response.ok) throw new Error('The local restart receipt could not be cleared.');
    const url = new URL(window.location.href);
    url.searchParams.delete('scpy-restart');
    window.history.replaceState(window.history.state, '', url.pathname+url.search+url.hash);
  })();
  return finished;
}
export async function loadRestartInputs(settings) {
  if (!receipt) return {};
  if (!recovered) recovered = (async () => {
    const response = await ServerConnection.makeRequest(endpoint(settings), {method:'GET', cache:'no-store'}, settings);
    const result = await response.json();
    if (!response.ok) throw new Error(result.message || 'The unsent drafts could not be restored.');
    if (!Object.keys(result.inputs).length) await finish(settings);
    return result.inputs;
  })();
  return recovered;
}
export async function restoreInput(settings, id, apply) {
  const inputs = await loadRestartInputs(settings);
  if (!inputs[id]) return;
  if (apply(inputs[id]) === false) return;
  delete inputs[id];
  if (!Object.keys(inputs).length) await finish(settings);
}
