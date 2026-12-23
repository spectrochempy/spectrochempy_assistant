import {notebookRequest} from '../editor-adapters/jupyterlab/notebook-actions.cjs';

// Ask the study kernel for a bounded static API lookup. The expression is
// fixed by notebookRequest; the notebook cells are never run or changed.
export async function inspectApi(widget, query) {
  const {kernelExpression} = notebookRequest('lookup_api', query);
  const kernel = widget.sessionContext.session?.kernel;
  if (kernel?.status !== 'idle') throw Error('Wait for an idle notebook kernel.');
  const reply = await kernel.requestExecute({
    code: '', silent: true, store_history: false, allow_stdin: false,
    user_expressions: {api: kernelExpression},
  }).done;
  const value = reply.content.user_expressions?.api;
  const data = value?.data?.['application/json'];
  if (widget.isDisposed || widget.sessionContext.session?.kernel !== kernel || value?.status !== 'ok' || !data) {
    throw Error(value?.evalue || 'Check the current kernel and retry.');
  }
  return data;
}
