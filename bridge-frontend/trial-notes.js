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
  const focus = trial.workflow;
  if (focus) field(fr ? 'Étape sélectionnée à la sauvegarde' : 'Focus at save',
    focus.title + ' · ' + focus.step);
  field(fr ? 'Entrées déclarées' : 'Declared inputs', Object.keys(trial.inputs).join(', '));
  field(fr ? 'Paramètres déclarés' : 'Declared parameters', trial.parameters);
  field(fr ? 'Sorties conservées' : 'Saved outputs', Object.keys(trial.outputs).join(', '));
  field(fr ? 'Observation' : 'Observation', trial.observation);
  field(fr ? 'Révision du projet' : 'Project revision',
    trial.path + '\nSHA-256 · ' + trial.sha256 + '\nSpectroChemPy ' + trial.spectrochempy);
  return lines.join('\n') + '\n';
}

export function appendTrialNote(model, trial, language) {
  const before = model.getSource();
  if (before.includes(`<!-- scpy-trial:${trial.id} -->`)) return false;
  model.updateSource(before.length, before.length, (before ? '\n\n' : '') + trialNote(trial, language));
  return true;
}
