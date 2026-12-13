// The source name identifies a reviewed match. It does not prove which fit produced the data.
const labels = {
  n_components:'Components', n_iter:'Iterations', returned_iteration:'Returned iteration',
  converged:'Converged', convergence_reason:'Stopping reason', reconstruction_error:'Reconstruction error',
  residual_change:'Residual change', profile_change:'Profile change', residual_std:'Residual SD',
  explained_variance_ratio:'Explained variance per component', n_features_in:'Features',
  n_valid:'Valid pairs', n_splits:'Folds', rmsecv:'RMSECV', rmsep:'RMSEP', r2:'R²',
  bias:'Bias', mae:'MAE', phc0:'Zero-order phase (°)', phc1:'First-order phase (°)',
  pivot:'Pivot', exptc:'Exponential time constant', axis:'Axis'
};

function formatMetric(metric, exact=false) {
  if (!metric) return '';
  const show = value => {
    if (value == null) return 'undefined';
    if (typeof value !== 'number' || exact || Number.isInteger(value)) return String(value);
    return String(Number(value.toPrecision(6)));
  };
  const text = Array.isArray(metric.value) ? metric.value.map(show).join(', ') : show(metric.value);
  return text + (metric.units ? ' ' + metric.units : '');
}

function source(item) {
  const role = item.roles.length === 1 && item.roles[0] === item.variable ? '' : ' (' + item.roles.join(', ') + ')';
  return item.method + ' · ' + item.source + ' → ' + item.variable + role;
}

export function resultSummary(trial, exact=false) {
  if (!Array.isArray(trial?.result_diagnostics)) return '';
  return trial.result_diagnostics.map(item => {
    if (!item || !Array.isArray(item.roles) || !item.metrics) return 'Invalid diagnostic record';
    const lines = Object.entries(item.metrics).map(([name,metric]) =>
      (labels[name] || name) + ' · ' + formatMetric(metric,exact));
    return [source(item),...lines].join('\n');
  }).join('\n\n');
}

export function diagnosticRows(pair) {
  if (!pair.some(t=>t.result_diagnostics?.length)) return [];
  const [a,b] = pair.map(t=>t.result_diagnostics?.[0]);
  // Pair metrics only when neither side has competing sources or a different method.
  if (!a || !b || a.method !== b.method ||
      !pair.every(t=>t.result_diagnostics.length === 1 && t.result_diagnostics[0].metrics &&
        Array.isArray(t.result_diagnostics[0].roles))) {
    return [['Matched diagnostics',trial=>resultSummary(trial,true)]];
  }
  const rows = [['Matched diagnostics',trial=>source(trial.result_diagnostics[0])]];
  for (const key of new Set([...Object.keys(a.metrics), ...Object.keys(b.metrics)])) {
    const left = a.metrics[key], right = b.metrics[key];
    // Preserve visible differences even when they fall beyond six significant digits.
    const exact = formatMetric(left) === formatMetric(right) &&
      formatMetric(left,true) !== formatMetric(right,true);
    rows.push([labels[key] || key, trial=>formatMetric(trial.result_diagnostics[0].metrics[key],exact)]);
  }
  return rows;
}

export function selectedDiagnostics(rows) {
  return rows.filter(row => row.box.checked && !row.label.hidden).map(row => row.item.token);
}
