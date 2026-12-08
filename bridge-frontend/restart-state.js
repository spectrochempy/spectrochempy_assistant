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
export function pendingReceipt() { return finished ? null : receipt; }
async function consume(settings, ids) {
  const response = await ServerConnection.makeRequest(endpoint(settings), {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({consumed:ids})
  }, settings);
  if (!response.ok) throw new Error('The restored draft could not be acknowledged. Retry before restarting.');
  const result = await response.json();
  if (result.remaining === 0) {
    finished = true;
    const url = new URL(window.location.href);
    url.searchParams.delete('scpy-restart');
    window.history.replaceState(window.history.state, '', url.pathname+url.search+url.hash);
  }
}
export async function loadRestartInputs(settings) {
  if (!receipt) return {};
  if (!recovered) recovered = (async () => {
    const response = await ServerConnection.makeRequest(endpoint(settings), {method:'GET', cache:'no-store'}, settings);
    const result = await response.json();
    if (!response.ok) throw new Error(result.message || 'The unsent drafts could not be restored.');
    await consume(settings, []);
    return result.inputs;
  })();
  return recovered;
}
export async function restoreInput(settings, id, apply) {
  const inputs = await loadRestartInputs(settings);
  if (!inputs[id]) return;
  if (apply(inputs[id]) === false) return;
  await consume(settings, [id]);
  delete inputs[id];
}
