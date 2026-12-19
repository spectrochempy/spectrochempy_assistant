// Display validated text only. Agent content must never become HTML or Markdown.
export function workflowReview(element, preview) {
  const node=element('div','scpy-guide-dialog');
  node.append(element('p','','Replace the saved workflow and pause automatic linking? The notebook stays unchanged. No cells will run.'));
  for (const [heading,guides] of [['Current workflow',preview.before],['Proposed workflow',preview.after]]) {
    node.append(element('h3','',heading));
    if (!guides.length) node.append(element('p','','No methods'));
    for (const [index,guide] of guides.entries()) {
      const card=element('section','scpy-assistant-card');
      card.style.overflowWrap='anywhere';
      card.append(element('strong','', (index+1)+'. '+guide.title),
        element('div','scpy-assistant-muted',[guide.id,guide.instance].filter(Boolean).join(' · ')));
      const describe=key=>key.startsWith('step-') ? 'Step '+(Number(key.slice(5))+1) : key;
      if (guide.target) card.append(element('p','','Focus · '+describe(guide.target)));
      const steps=element('ol');
      for (const step of guide.steps) {
        const row=element('li','',(step.enabled?'':'Disabled · ')+step.text+(step.generated_fit?' (automatic fit)':''));
        row.style.whiteSpace='pre-wrap';
        steps.append(row);
      }
      card.append(steps);
      for (const key of new Set([...Object.keys(guide.progress||{}),...Object.keys(guide.cell_links||{})])) {
        card.append(element('div','',[describe(key),guide.progress?.[key],guide.cell_links?.[key]?.join(', ')].filter(Boolean).join(' · ')));
      }
      node.append(card);
    }
  }
  return node;
}

export function workflowReviewer({current,persistence,confirm,save}) {
  let reviewing=false, pending=null;
  const conflict={status:'revision_conflict'};
  return async ({preview,approval})=>{
    if (reviewing) return {status:'busy'};
    if (approval) {
      if (pending?.token!==approval) return conflict;
      const {valid,apply}=pending;
      pending=null;
      if (!valid()) return conflict;
      reviewing=true;
      try { return await save(apply); }
      finally { reviewing=false; }
    }
    const state=current(preview);
    if (!state || pending) return {status:'busy'};
    const folder=preview.study;
    const entry=persistence.entries.get(folder);
    const sequence=entry?.sequence;
    const clean=()=>entry?.loaded && !entry.error && !entry.dirty && entry.sequence===sequence &&
      persistence.entries.get(folder)===entry && entry.revision===preview.context_revision;
    const valid=()=>current(preview)===state && clean();
    if (!valid()) return conflict;
    reviewing=true;
    try {
      if (!await confirm(preview)) return {status:'dismissed'};
      if (!valid()) return conflict;
      const token=crypto.randomUUID();
      const apply=async()=>{
        if (!clean()) return conflict;
        // A fresh writer enforces strict revision checks even in this window.
        const saved=await persistence.write(folder,{
          workflow_proposal:{study_id:preview.study_id,notebook:preview.notebook},
          revision:entry.revision,writer:crypto.randomUUID(),sequence:1,guides:preview.after
        });
        if (!clean()) return {status:'saved_with_local_edits',context_revision:saved.revision};
        entry.revision=saved.revision;
        state.guides=saved.guides;
        state.manualWorkflow=true;
        return {status:'applied',context_revision:saved.revision};
      };
      pending={token,valid,apply};
      setTimeout(()=>{if (pending?.token===token) pending=null;},10000).unref?.();
      return {status:'approved',approval:token};
    } finally { reviewing=false; }
  };
}
