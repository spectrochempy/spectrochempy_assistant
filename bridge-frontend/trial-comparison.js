import {diagnosticRows} from './result-diagnostics.js';
// Compare recorded evidence only. Free text and scientific judgements stay with the author.
export function compareTrials(index, left, right) {
  const pair = [left,right];
  const warnings = [];
  const keys = trial => Object.keys(trial.inputs).sort();
  const inputs = trial => keys(trial).map(key => [key,trial.inputs[key]]);
  const restored = (trial,key) => Object.values(trial.restored_inputs || {})
    .some(mapping => mapping[key] === trial.inputs[key]);
  if (pair.some(t => !keys(t).length)) warnings.push('Missing input records. A shared starting point cannot be established.');
  else if (JSON.stringify(inputs(left)) !== JSON.stringify(inputs(right))) {
    warnings.push('The saved inputs differ. Check the source, preprocessing and data split.');
  }
  if (pair.some(t => keys(t).some(key => !restored(t,key)))) warnings.push('Some inputs are manually declared.');
  if (pair.some(t => !t.workflow)) warnings.push('Workflow context is incomplete.');
  else if (left.workflow.id !== right.workflow.id || left.workflow.target !== right.workflow.target ||
           left.workflow.step !== right.workflow.step) {
    warnings.push('Different workflow steps. Check that the results answer the same question.');
  }
  if (left.spectrochempy !== right.spectrochempy) warnings.push('SpectroChemPy versions differ.');
  const describe = trial => Object.keys(trial.outputs).sort().map(key => {
    const data = index.datasets[key];
    return [data.variable,data.shape.join(' × '),data.units].filter(Boolean).join(' · ');
  }).join('\n');
  const fingerprints = t => Object.entries(t.outputs).map(([key,hash]) =>
    [index.datasets[key].variable,hash]).sort();
  if (pair.some(t=>t.result_diagnostics?.length)) {
    warnings.push('Check targets, units, validation splits and stopping criteria. A match does not establish scientific comparability.');
  }
  const rows = [
    ['Workflow focus', t => t.workflow && [t.workflow.title,t.workflow.step].join(' · ')],
    ['Inputs', t => keys(t).map(k => k + (restored(t,k) ? ' · restored' : ' · declared')).join('\n')],
    ['Parameters', t => t.parameters],
    ...diagnosticRows(pair),
    ['Reported diagnostics', t => t.diagnostics],
    ['Results', describe],
    ['Output fingerprints', t => fingerprints(t).map(([name,hash])=>name + ' · ' + hash.slice(0,12) + '…').join('\n')],
    ['Observation', t => t.observation],
    ['SpectroChemPy', t => t.spectrochempy],
    ['Saved', t => new Date(t.saved).toLocaleString()]
  ].map(([label,read]) => {
    const values = pair.map(t => read(t) || 'Not recorded');
    const different = label === 'Output fingerprints'
      ? JSON.stringify(fingerprints(left)) !== JSON.stringify(fingerprints(right))
      : label !== 'Saved' && values[0] !== values[1];
    return {label,values,different};
  });
  return {rows,warnings};
}

export function validDecisions(index) {
  if (index.decisions === undefined) return true;
  if (!Array.isArray(index.decisions)) return false;
  const trials = new Map(index.trials.map(t=>[t.id,t]));
  const latest = new Map();
  const same = (left,right) => left && Object.keys(left).length === Object.keys(right).length &&
    Object.keys(right).every(key=>left[key] === right[key]);
  return index.decisions.every(d => {
    if (!d || !['id','label','author','status','scope','justification','checks','saved'].every(k=>typeof d[k] === 'string') ||
        !/^decision_[a-f0-9]{32}$/.test(d.id) || !['provisional','confirmed'].includes(d.status) ||
        d.selection?.decision_id !== d.id || !['option_1','option_2'].includes(d.selection.option_id) ||
        Object.keys(d.options || {}).length !== 2 || Object.keys(d.evidence || {}).length !== 2) return false;
    const previous = latest.get(d.id);
    if (d.revision !== (previous?.revision || 0) + 1) return false;
    latest.set(d.id,d);
    return ['option_1','option_2'].every(id => {
      const e = d.evidence[id];
      const trial = trials.get(e?.trial_id);
      return trial && typeof d.options[id]?.label === 'string' &&
        (!previous || (previous.evidence[id].trial_id === e.trial_id &&
          previous.options[id].label === d.options[id].label)) &&
        e.archive_sha256 === trial.sha256 && same(e.inputs,trial.inputs) && same(e.outputs,trial.outputs);
    }) && d.evidence.option_1.trial_id !== d.evidence.option_2.trial_id;
  });
}

export function latestDecisions(index) {
  const latest = new Map();
  for (const decision of index.decisions || []) latest.set(decision.id, decision);
  return [...latest.values()];
}

export function chosenTrial(decision) {
  return decision.evidence[decision.selection.option_id].trial_id;
}

// ASTRA 0.1.0rc3 uses two separate mappings. This is a preview of fields,
// not an analysis or a complete universe. A choice justification is local.
export function astraMapping(d) {
  return {
    decisions:{[d.id]:{label:d.label,options:d.options}},
    selection:{[d.id]:d.selection.option_id}
  };
}

export function decisionNote(d,language) {
  const fr = language === 'fr';
  const lines = ['### ' + (fr ? 'Décision' : 'Decision') + ' · ' + d.saved,
    '', '<!-- scpy-decision:' + d.id + ':' + d.revision + ' -->'];
  const field = (title,value) => {
    if (value) lines.push('', '**' + title + '**', '', ...value.split(/\r\n?|\n/).map(line => '    ' + line));
  };
  field('Question',d.label);
  field(fr ? 'Options examinées' : 'Options considered',Object.entries(d.options).map(([id,option]) =>
    option.label + ' · ' + d.evidence[id].trial_id + ' · ' + Object.keys(d.evidence[id].outputs).join(', ')).join('\n'));
  const status = fr ? (d.status === 'confirmed' ? 'confirmée' : 'provisoire') : d.status;
  field(fr ? 'Option retenue' : 'Selected option',d.options[d.selection.option_id].label + ' · ' + status);
  field(fr ? 'Justification' : 'Rationale',d.justification);
  field(fr ? 'Portée' : 'Scope',d.scope);
  field(fr ? 'Contrôles en attente' : 'Pending checks',d.checks);
  field(fr ? 'Auteur et révision' : 'Author and revision',d.author + ' · v' + d.revision);
  return lines.join('\n') + '\n';
}

function el(tag,text,cls) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function action(text,click,cls='') {
  const button = el('button',text,cls);
  button.type = 'button';
  button.onclick = click;
  return button;
}

function decisionForm(index,pair,previous,save,cancel,complete) {
  const form = el('form',null,'scpy-decision-form');
  const field = (title,value,max,tag='input') => {
    const label = el('label',title);
    const input = el(tag);
    input.value = value || '';
    if (max) input.maxLength = max;
    input.required = true;
    label.append(input);
    form.append(label);
    return input;
  };
  const question = field('Decision question',previous?.label,160);
  question.placeholder = 'e.g. How many components should we retain?';
  const labels = pair.map((trial,i) => {
    const title = 'Trial ' + (index.trials.indexOf(trial)+1);
    const input = field(title + ' · option label',previous?.options['option_'+(i+1)].label ||
      (pair[0].label === pair[1].label ? title + ' · ' : '') + trial.label,160);
    input.readOnly = Boolean(previous);
    return input;
  });
  const choice = field('Retain','',0,'select');
  choice.append(new Option('Choose an option…',''));
  labels.forEach((input,i) => {
    const option = new Option(input.value,'option_'+(i+1));
    choice.append(option);
    input.oninput = () => {option.textContent = input.value;};
  });
  choice.value = previous?.selection.option_id || '';
  const status = field('Status','',0,'select');
  status.append(new Option('Provisional','provisional'),new Option('Confirmed','confirmed'));
  const author = field('Author','',120);
  const scope = field('Scope',previous?.scope,300);
  scope.placeholder = 'e.g. NH₄Y spectra, 3800–3000 cm⁻¹';
  const justification = field('Rationale',previous?.justification,2000,'textarea');
  const checks = field('Pending checks (optional)',previous?.checks,2000,'textarea');
  checks.required = false;
  const message = el('p');
  message.setAttribute('role','alert');
  const buttons = el('div',null,'scpy-decision-actions');
  const submit = el('button',previous ? 'Save revision' : 'Save decision','primary');
  submit.type = 'submit';
  buttons.append(action('Cancel',cancel),submit);
  form.append(message,buttons);
  form.onsubmit = async event => {
    event.preventDefault();
    if (submit.disabled) return;
    const values = {
      trials:pair.map(t=>t.id),label:question.value,labels:{option_1:labels[0].value,option_2:labels[1].value},
      option_id:choice.value,status:status.value,author:author.value,scope:scope.value,
      justification:justification.value,checks:checks.value,decision_id:previous?.id,revision:previous?.revision
    };
    const controls = [...form.elements];
    controls.forEach(control=>{control.disabled=true;});
    message.textContent = 'Saving…';
    try {
      await save(values);
      complete();
    } catch (error) {
      message.textContent = error.message;
      controls.forEach(control=>{control.disabled=false;});
    }
  };
  return form;
}

export function comparisonView(index,pair,actions,back,focusDecision) {
  const root = el('section',null,'scpy-comparison');
  const bar = el('div',null,'scpy-decision-actions');
  const content = el('div');
  const {rows,warnings} = compareTrials(index,...pair);
  const table = el('table');
  const header = el('tr');
  header.append(el('th','Comparison'));
  for (const trial of pair) header.append(el('th','Trial ' + (index.trials.indexOf(trial)+1) + ' · ' + trial.label));
  table.append(header);
  for (const {label,values,different} of rows) {
    const row = el('tr',null,different ? 'different' : '');
    row.append(el('th',label),...values.map(value=>el('td',value)));
    table.append(row);
  }
  root.append(bar);
  for (const warning of warnings) root.append(el('div',warning,'scpy-comparison-warning'));
  root.append(el('p','Shading marks differences in saved records. Review scientific comparability before deciding.'),table,content);
  const edit = previous => {
    const ordered = previous ? ['option_1','option_2'].map(id =>
      pair.find(t=>t.id===previous.evidence[id].trial_id)) : pair;
    const form = decisionForm(index,ordered,previous,actions.save,()=>show(),()=>show(index.decisions.at(-1)));
    bar.replaceChildren(el('strong',previous ? 'Revise decision' : 'Record decision'));
    content.replaceChildren(form);
    form.querySelector('input').focus();
    form.scrollIntoView({block:'nearest'});
  };
  const show = focus => {
    bar.replaceChildren(action('← Trial history',back),action('Record decision…',()=>edit(), 'primary'));
    content.replaceChildren();
    for (const current of latestDecisions(index).reverse()) {
      if (!pair.every(t=>Object.values(current.evidence).some(e=>e.trial_id===t.id))) continue;
      const group = el('details',null,'scpy-decision');
      group.open = !focus || current.id === focus.id;
      const chosen = current.options[current.selection.option_id].label;
      group.append(el('summary',current.label + ' · ' + chosen + ' · ' + current.status + ' · v' + current.revision));
      group.append(action('Revise…',()=>edit(current)));
      for (const d of index.decisions.filter(d=>d.id===current.id).reverse()) {
        const revision = el('section');
        revision.append(el('strong','v' + d.revision + ' · ' + d.options[d.selection.option_id].label + ' · ' + d.status),
          el('p',d.author + ' · ' + new Date(d.saved).toLocaleString() + ' · ' + d.scope),
          el('p',d.label),el('p',d.justification));
        if (d.checks) revision.append(el('p','Pending checks · ' + d.checks));
        const preview = el('details');
        preview.append(el('summary','Preview journal entry'),el('pre',decisionNote(d,actions.language)),
          action('Add to study notes',()=>actions.note(d)));
        const mapping = el('details');
        const {decisions,selection} = astraMapping(d);
        mapping.append(el('summary','ASTRA mapping · experimental'),
          el('p','0.1.0rc3 · Partial fields only. Review the options before reuse.'),
          el('strong','Analysis · decisions'),el('pre',JSON.stringify(decisions,null,2)),
          el('strong','Universe · decisions'),el('pre',JSON.stringify(selection,null,2)));
        revision.append(preview,mapping);
        group.append(revision);
      }
      content.append(group);
      if (current.id === focus?.id) group.scrollIntoView({block:'start'});
    }
  };
  show(focusDecision);
  return root;
}
