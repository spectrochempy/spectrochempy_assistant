// Snapshot only. Never activate a tab or return notebook content.
export function studySelection(study, widget, path, boundId) {
  if (!study) return {status: 'none'};
  if (widget?.isDisposed || !study.study_id) return {status: 'unavailable'};
  const notebook = widget?.content?.model?.cells ? widget.content : null;
  if ((path && !path.startsWith(study.folder + '/')) ||
      (notebook && path !== study.notebook) || (boundId && boundId !== study.study_id)) {
    return {status: 'ambiguous'};
  }
  const cell = notebook?.activeCell?.model;
  return {
    status: 'selected', study: study.folder, study_id: study.study_id, title: study.title,
    notebook: study.notebook, active_notebook: notebook ? path : null,
    active_cell: cell ? {id: cell.id, index: notebook.activeCellIndex, type: cell.type} : null
  };
}
