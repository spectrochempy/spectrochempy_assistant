export function studyForPath(path, studies) {
  return studies.find(study => path.startsWith(study.folder + '/'));
}

export function otherStudyDocuments(widgets, contextFor, studies, target) {
  const documents = new Map();
  for (const widget of widgets) {
    const context = contextFor(widget);
    if (!context || widget.isDisposed || context.path.endsWith('.chat')) continue;
    const study = studyForPath(context.path, studies);
    if (!study || study.folder === target.folder) continue;
    let document = documents.get(context);
    if (!document) {
      document = {path:context.path, context, widgets:[], raw:context.path.startsWith(study.folder + '/data/')};
      documents.set(context, document);
    }
    document.widgets.push(widget);
  }
  return [...documents.values()];
}

export function studySaveRestriction(dirty) {
  if (dirty.some(document => document.raw || document.context.contentsModel?.writable === false)) {
    return 'A modified file is in a data folder or is read-only. Save a separate copy or resolve those edits manually before closing it.';
  }
  if (new Set(dirty.map(document => document.path)).size !== dirty.length) {
    return 'A file has several independently modified views. Reconcile them or save separate copies before closing their tabs.';
  }
  return '';
}

export async function prepareStudyClose(target, {documents, choose, current, close, pause, reopen = async () => {}}) {
  const plan = documents();
  const dirty = plan.filter(document => document.context.model.dirty);
  const decision = dirty.length ? await choose(target, dirty) : 'save';
  if (!current() || decision === 'cancel') return null;
  if (decision === 'keep') return {closeTabs:false};
  const validPlan = () => {
    const live = documents();
    if (live.length !== plan.length || plan.some(document => document.context.path !== document.path ||
      !live.some(other => other.path === document.path && other.context === document.context))) {
      throw new Error('The open study files changed. No further tabs were closed; retry the study change.');
    }
  };
  validPlan();
  if (plan.some(document => document.context.model.dirty && !dirty.includes(document))) {
    throw new Error('Another study file has new unsaved changes. Retry the study change to review them.');
  }
  const restriction = studySaveRestriction(dirty);
  if (restriction) throw new Error(restriction);
  const release = pause();
  try {
    for (const document of dirty) {
      if (!current()) {release(); return null;}
      validPlan();
      const liveRestriction = studySaveRestriction(documents().filter(other => other.context.model.dirty));
      if (liveRestriction) throw new Error(liveRestriction);
      await document.context.save();
      if (document.context.model.dirty) throw new Error(`Saving ${document.path} did not finish. Its tab was kept open.`);
    }
    if (!current()) {release(); return null;}
    validPlan();
    if (plan.some(document => document.context.model.dirty)) {
      throw new Error('A study file changed while saving. Its tabs were kept open; retry when editing has finished.');
    }
    for (const document of plan) {
      if (document.widgets.every(widget => widget.isDisposed)) continue;
      if (!current()) {release(); return null;}
      if (document.context.model.dirty) throw new Error(`${document.path} has new unsaved changes. Its tab was kept open.`);
      await close(document);
      if (document.widgets.some(widget => !widget.isDisposed)) throw new Error(`Closing ${document.path} was cancelled. The study did not change.`);
    }
    return {closeTabs:true, release, resumeInput:release.resumeInput};
  } catch (error) {
    try {
      if (current()) {
        release.resumeInput?.();
        for (const document of plan) {
          if (document.widgets.some(widget => widget.isDisposed)) await reopen(document);
        }
      }
    } catch (restoreError) {
      throw new Error(`${error.message} Some tabs could not be reopened: ${restoreError.message}`);
    } finally {release();}

    throw error;
  }
}
