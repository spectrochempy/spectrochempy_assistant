import {resultSummary} from './result-diagnostics.js';
import {decisionNote} from './trial-comparison.js';

export function restoredSummary(trial, fr = false) {
  return Object.entries(trial.restored_inputs || {}).flatMap(([name,inputs]) =>
    Object.keys(inputs).map(key => {
      const parent = trial.parent_trials?.[key];
      return key + ' → ' + name + (parent ? (fr ? ' · essai ' : ' · trial ') + parent : '');
    })).join('\n');
}

export function pathSummary(paths) {
  return Object.entries(paths).map(([name,path]) =>
    name + ' · ' + path.map(ref => '[' + ref.execution + ']').join(' → ')).join('\n');
}

// Format an explicit declaration in the study language, independently of the editor.
export function trialNote(trial, language) {
  const fr = language === 'fr';
  const lines = [
    `### ${fr ? 'Essai' : 'Trial'} · ${trial.saved}`,
    '',
    `<!-- scpy-trial:${trial.id} -->`
  ];
  // Keep user text literal in Markdown, including multiline observations.
  const field = (name, value) => {
    if (value) lines.push('', '**' + name + '**', '', ...value.split(/\r\n?|\n/).map(line => '    ' + line));
  };
  field(fr ? 'Nom' : 'Name', trial.label);
  field(fr ? 'Entrées restaurées confirmées' : 'Confirmed restored inputs', restoredSummary(trial, fr));
  if (trial.cell_paths) {
    const refs = new Map(Object.values(trial.cell_paths).flat().map(ref => [ref.execution,ref]));
    const lines = [...refs.values()].sort((a,b) => a.execution - b.execution)
      .map(ref => '[' + ref.execution + '] · ' + ref.id + ' · SHA-256 ' + ref.sha256);
    field(fr ? 'Cellules associées par le chercheur' : 'Cells linked by researcher',
      [trial.notebook,pathSummary(trial.cell_paths),...lines].join('\n'));
  } else if (trial.cell) {
    const {id,execution,sha256} = trial.cell;
    field(fr ? 'Cellule associée par le chercheur' : 'Cell linked by researcher',
      trial.notebook + ' · [' + execution + '] · ' + id + '\nSHA-256 · ' + sha256);
  }
  const focus = trial.workflow;
  if (focus) field(fr ? 'Étape sélectionnée à la sauvegarde' : 'Focus at save',
    focus.title + ' · ' + focus.step);
  field(fr ? 'Entrées déclarées' : 'Declared inputs', Object.keys(trial.inputs).join(', '));
  field(fr ? 'Paramètres déclarés' : 'Declared parameters', trial.parameters);
  field(fr ? 'Sorties conservées' : 'Saved outputs', Object.keys(trial.outputs).join(', '));
  field(fr ? 'Diagnostics associés' : 'Matched diagnostics',resultSummary(trial,true));
  field(fr ? 'Diagnostics déclarés' : 'Reported diagnostics',trial.diagnostics);
  field('Observation', trial.observation);
  field(fr ? 'Révision du projet' : 'Project revision',
    trial.path + '\nSHA-256 · ' + trial.sha256 + '\nSpectroChemPy ' + trial.spectrochempy);
  return lines.join('\n') + '\n';
}

export function appendTrialNote(model, trial, language, decision=false) {
  const before = model.getSource();
  const marker = decision ? 'decision:' + trial.id + ':' + trial.revision : 'trial:' + trial.id;
  if (before.includes('<!-- scpy-' + marker + ' -->')) return false;
  model.updateSource(before.length, before.length, (before ? '\n\n' : '') + (decision ? decisionNote : trialNote)(trial, language));
  return true;
}
