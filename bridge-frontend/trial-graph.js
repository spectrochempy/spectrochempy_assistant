import {resultSummary} from './result-diagnostics.js';
import {chosenTrial,comparisonView,latestDecisions,validDecisions} from './trial-comparison.js';

// The project index is cumulative. Only an earlier, unique producer with
// the same key AND fingerprint can supply an input to a later trial.
export function trialGraph({datasets,trials = []}) {
  const sources = new Map(), producers = new Map(), ids = new Set();
  const nodes = [], edges = [];
  let incomplete = false;
  const matches = (key,hash) => Object.hasOwn(datasets,key) && datasets[key].fingerprint === hash;
  for (const [i,trial] of trials.entries()) {
    if (ids.has(trial.id)) return {nodes:[],edges:[],incomplete:true};
    ids.add(trial.id);
    const outputs = Object.keys(trial.outputs).filter(key => matches(key,trial.outputs[key]));
    if (outputs.length !== Object.keys(trial.outputs).length) incomplete = true;
    const node = {trial,number:i+1,label:trial.label,outputs,level:0};
    nodes.push(node);
    for (const key of Object.keys(trial.outputs)) {
      if (producers.has(key)) incomplete = true;
      producers.set(key,producers.has(key) || !matches(key,trial.outputs[key]) ? null : node);
    }
  }
  for (const node of nodes) {
    const {trial} = node;
    const variables = new Set(node.outputs.map(key => datasets[key].variable));
    for (const [key,hash] of Object.entries(trial.inputs)) {
      if (!matches(key,hash)) { incomplete = true; continue; }
      const parent = trial.parent_trials?.[key];
      const restored = Object.entries(trial.restored_inputs || {})
        .filter(([,inputs]) => inputs[key] === hash).map(([name]) => name);
      let from = producers.get(key);
      if (restored.some(name => !variables.has(name)) ||
          from === null || from?.number >= node.number ||
          (parent && (parent !== from?.trial.id || !restored.length)) ||
          (from && restored.length && !parent)) {
        incomplete = true;
        continue;
      }
      if (!from) {
        if (!sources.has(key)) sources.set(key,{label:key,outputs:[key],level:0});
        from = sources.get(key);
      }
      node.level = Math.max(node.level,from.level + 1);
      edges.push({from,to:node,key,restored});
    }
  }
  return {nodes:[...sources.values(),...nodes],edges,incomplete};
}

const width = 186, height = 94, gap = 62, pitch = 122, pad = 18;

export function layoutGraph(nodes) {
  const columns = [];
  for (const node of nodes) (columns[node.level] ??= []).push(node);
  const rows = Math.max(1,...columns.map(column => column.length));
  const positions = new Map();
  columns.forEach((column,level) => column.forEach((node,i) => {
    positions.set(node,{
      x:pad + level * (width + gap),
      y:pad + (i + (rows-column.length)/2) * pitch
    });
  }));
  return {positions,width:2*pad+columns.length*(width+gap)-gap,height:2*pad+rows*pitch+height-pitch};
}

function item(tag,cls,text) {
  const el = document.createElement(tag);
  el.className = cls;
  if (text != null) el.textContent = text;
  return el;
}

function connector(svg, start, end, solid, offset) {
  const x = start.x + width, y = start.y + height/2 + offset;
  const tx = end.x - 3, ty = end.y + height/2 + offset;
  const path = document.createElementNS(svg.namespaceURI,'path');
  // Route long links above the cards in intervening columns.
  const route = tx-x > gap
    ? 'H' + (x+16) + ' V7 H' + (tx-16) + ' V' + ty + ' H' + tx
    : 'C' + (x+34) + ' ' + y + ' ' + (tx-34) + ' ' + ty + ' ' + tx + ' ' + ty;
  path.setAttribute('d','M' + x + ' ' + y + route);
  path.setAttribute('class',solid ? 'restored' : 'declared');
  const tip = document.createElementNS(svg.namespaceURI,'path');
  tip.setAttribute('d','M' + (tx-6) + ' ' + (ty-4) + ' l6 4 -6 4');
  tip.setAttribute('class',solid ? 'restored' : 'tip');
  svg.append(path,tip);
  return [path,tip];
}

export function graphView(index,load,actions) {
  const {nodes,edges,incomplete} = trialGraph(index);
  const root = item('div','scpy-lineage');
  if (incomplete) root.append(item('p','scpy-lineage-warning',
    'Some records disagree or are missing. Unverified links are omitted. Check study.json.'));
  if (!nodes.length) return root;
  const decisionsOK = validDecisions(index);
  if (!decisionsOK) root.append(item('p','scpy-lineage-warning',
    'Decision history is inconsistent. Check study.json before recording another decision.'));
  const legend = item('div','scpy-lineage-legend');
  legend.append(item('strong','',index.trials.length + (index.trials.length === 1 ? ' trial' : ' trials')),
    item('span','restored','Restored and confirmed'),item('span','declared','Declared input'));
  const viewport = item('div','scpy-lineage-scroll');
  const board = item('div','scpy-lineage-board');
  const layout = layoutGraph(nodes);
  board.style.width = layout.width + 'px';
  board.style.height = layout.height + 'px';
  const svg = document.createElementNS('http://www.w3.org/2000/svg','svg');
  svg.setAttribute('aria-hidden','true');
  svg.setAttribute('width',layout.width);
  svg.setAttribute('height',layout.height);
  board.append(svg);
  viewport.append(board);
  const details = item('div','scpy-lineage-details');
  details.setAttribute('aria-live','polite');
  root.append(legend,viewport,details);

  const links = new Map();
  const groups = new Map();
  const order = new Map(nodes.map((node,i) => [node,i]));
  for (const edge of edges) {
    const key = order.get(edge.from) + '-' + edge.to.number;
    if (!groups.has(key)) groups.set(key,new Map());
    groups.get(key).set(Boolean(edge.restored.length),edge);
  }
  for (const group of groups.values()) {
    for (const [solid,edge] of group) {
      links.set(edge,connector(svg,layout.positions.get(edge.from),layout.positions.get(edge.to),
        solid,group.size === 1 ? 0 : solid ? -6 : 6));
    }
  }
  const cards = new Map();
  const caption = node => node.trial ? 'Trial ' + node.number : 'Saved input';
  const navigate = (node,label) => {
    const button = item('button','scpy-lineage-link',label);
    button.onclick = () => {
      select(node);
      cards.get(node).focus();
      cards.get(node).scrollIntoView({block:'nearest',inline:'nearest'});
    };
    return button;
  };
  function compare(node,pair,decision) {
    const view = comparisonView(index,pair,actions,() => {
      root.replaceChildren(legend,viewport,details);
      select(node);
      cards.get(node).focus();
    },decision);
    root.replaceChildren(view);
    if (decision) view.querySelector('details[open]')?.scrollIntoView({block:'start'});
    else view.querySelector('button').focus();
  }
  function select(node) {
    const {trial} = node;
    const decisions = decisionsOK ? latestDecisions(index) : [];
    for (const [other,card] of cards) {
      card.setAttribute('aria-pressed',String(node === other));
      const retained = decisions.some(d => chosenTrial(d) === other.trial?.id);
      card.querySelector('small').textContent = caption(other) + (retained ? ' · Selected' : '');
    }
    for (const [edge,parts] of links) {
      for (const part of parts) part.classList.toggle('related',edge.from === node || edge.to === node);
    }
    const info = item('div','scpy-lineage-info');
    info.append(item('h3','',caption(node) + ' · ' + node.label));
    const saved = trial?.saved || index.datasets[node.label]?.saved;
    if (saved) info.append(item('div','scpy-lineage-date',new Date(saved).toLocaleString()));
    if (trial && index.trials.length > 1 && !incomplete && decisionsOK) {
      const picker = item('select','scpy-compare-picker');
      picker.setAttribute('aria-label','Compare trials');
      picker.append(new Option('Compare with…',''));
      for (const [i,t] of index.trials.entries()) {
        if (t !== trial) picker.append(new Option('Trial ' + (i+1) + ' · ' + t.label,t.id));
      }
      picker.onchange = () => {
        const other = index.trials.find(t=>t.id===picker.value);
        if (other) compare(node,[trial,other]);
      };
      info.append(picker);
      for (const d of decisions) {
        const pair = ['option_1','option_2'].map(id=>index.trials.find(t=>t.id===d.evidence[id].trial_id));
        if (!pair.includes(trial)) continue;
        const link = item('button','scpy-lineage-link',d.label + ' · ' +
          d.options[d.selection.option_id].label + ' · ' + d.status);
        link.onclick = () => compare(node,pair,d);
        info.append(link);
      }
    }
    for (const [title,value] of [
      ['Step',trial?.workflow?.step],['Parameters',trial?.parameters],['Matched diagnostics',resultSummary(trial)],['Reported diagnostics',trial?.diagnostics],['Observation',trial?.observation]
    ]) {
      if (value) info.append(item('strong','',title),item('p','',value));
    }
    if (trial?.cell_paths) {
      info.append(item('strong','','Linked cells'));
      for (const [name,refs] of Object.entries(trial.cell_paths)) {
        info.append(item('p','',name + ' · ' + refs.map(ref => '[' + ref.execution + ']').join(' → ')));
      }
    }
    const data = item('div','scpy-lineage-data');
    const incoming = edges.filter(edge => edge.to === node);
    if (incoming.length) data.append(item('strong','','Inputs'));
    for (const {key,from,restored} of incoming) {
      const origin = from.trial ? caption(from) + ' · ' : '';
      data.append(navigate(from,origin + key + (restored.length ? ' → ' + restored.join(', ') : ' · declared')));
    }
    data.append(item('strong','',trial ? 'Saved outputs' : 'Dataset'));
    for (const key of node.outputs) {
      const row = item('div','scpy-lineage-result');
      const dataset = index.datasets[key];
      const title = item('span','',key);
      title.append(item('small','',[dataset.shape.join(' × '),dataset.units].filter(Boolean).join(' · ')));
      const button = item('button','scpy-lineage-load','Load');
      button.setAttribute('aria-label','Load ' + key);
      button.title = 'Verify and restore a copy in a new kernel variable';
      button.onclick = () => load(key);
      row.append(title,button);
      data.append(row);
      for (const edge of edges.filter(e => e.from === node && e.key === key)) {
        data.append(navigate(edge.to,'→ ' + caption(edge.to) + ' · ' + edge.to.label));
      }
    }
    details.replaceChildren(info,data);
    details.scrollTop = 0;
  }
  for (const node of nodes) {
    const {x,y} = layout.positions.get(node);
    const card = item('button','scpy-lineage-node' + (node.trial ? '' : ' source'));
    const subtitle = node.trial ? node.outputs.map(key => index.datasets[key].variable).join(' · ')
      : index.datasets[node.label].shape.join(' × ');
    card.append(item('small','',caption(node)),item('strong','',node.label),item('span','',subtitle));
    card.title = node.label;
    Object.assign(card.style,{left:x+'px',top:y+'px',width:width+'px',height:height+'px'});
    card.onclick = () => select(node);
    cards.set(node,card);
    board.append(card);
  }
  select(nodes.find(node => node.trial && node.trial.id===actions?.initialTrial) || nodes.find(node => node.trial));
  return root;
}
