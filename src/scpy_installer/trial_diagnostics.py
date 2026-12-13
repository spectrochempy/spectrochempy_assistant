"""Small, reviewable snapshots from public SpectroChemPy results in a live kernel."""

import hashlib
import json
import math


_FITS = {
    "MCRALS": ("n_iter", "returned_iteration", "converged", "convergence_reason",
               "reconstruction_error", "residual_change", "profile_change", "residual_std"),
    "PCA": ("explained_variance_ratio",),
    "PLSRegression": ("n_iter", "n_features_in"),
}


def _metric(value, defined=None):
    """Keep vector order, units and undefined positions. Never average targets."""
    import numpy as np

    if isinstance(value, str):
        return {"value": value[:160]}
    units = ""
    if hasattr(value, "units"):
        units = str(value.units or "")
        value = np.ma.array(value.data, mask=value.mask)
    array = np.ma.asarray(value)
    if not 0 < array.size <= 64 or array.dtype.kind not in "biuf":
        return None
    numbers = array.flatten().tolist()
    if defined is not None and len(defined) != len(numbers):
        return None
    values = [
        number if number is not None and math.isfinite(number)
        and (defined is None or defined[i]) else None
        for i, number in enumerate(numbers)
    ]
    return {"value": values if array.ndim else values[0], **({"units": units} if units else {})}


def _analysis(value, scp):
    """Inspect known result types only. Do not call fit, predict or evaluate."""
    kind = type(value)
    if kind is getattr(scp, "CrossValidationResult", None):
        method = "Cross-validation"
        outputs = {"oof_predictions": value.oof_predictions, "residuals": value.residuals}
        metrics = value.global_metrics
        fields = {"n_splits": _metric(value.n_splits)}
    elif kind is getattr(scp, "RegressionEvaluationResult", None):
        method = "Regression evaluation"
        outputs = {"predictions": value.predictions, "residuals": value.residuals}
        metrics = value.metrics
        fields = {}
    else:
        if kind in (scp.PCA, scp.PLSRegression, scp.MCRALS):
            result = value.result
        elif kind.__name__ == "AnalysisResult" and kind.__module__.startswith("spectrochempy."):
            result = value
        else:
            return None
        method = result.estimator
        if method not in _FITS:
            return None
        # Configuration can change after fitting. Count the fitted columns.
        role = {"PCA": "scores", "PLSRegression": "x_scores", "MCRALS": "C"}[method]
        scores = result.outputs.get(role)
        fields = {}
        if isinstance(scores, scp.NDDataset) and len(scores.shape) == 2:
            fields["n_components"] = _metric(scores.shape[1])
        for key in _FITS[method]:
            if key in result.diagnostics:
                fields[key] = _metric(result.diagnostics[key])
        return method, result.outputs, fields

    fields["n_valid"] = _metric(value.n_valid)
    for metric in metrics:
        fields[metric.name] = _metric(metric.values, metric.defined)
    return method, outputs, fields


def _phase(dataset):
    # The last recorded correction is neither a cumulative phase nor a quality score.
    for entry in reversed(getattr(dataset, "history_entries", ())):
        if entry.get("operation") == "pk":
            params = entry["parameters"]
            values = params["scientific_parameters"]
            fields = {k: _metric(values[k]) for k in ("phc0", "phc1", "pivot", "exptc") if k in values}
            if fields.get("exptc") is not None:
                # The kernel uses inverse coordinate units. Reading the current
                # coordinate is unsafe after a later conversion or axis edit.
                units = "unit unknown"
                try:
                    axis = dataset.dims.index(params["resolved_dim"])
                    stored = dataset.meta.exptc[axis]
                    if stored.magnitude == values["exptc"] and stored.units is not None:
                        units = str(stored.units) or units
                except (AttributeError, IndexError, KeyError, TypeError, ValueError):
                    pass
                fields["exptc"]["units"] = units
            if fields and params.get("resolved_dim"):
                fields["axis"] = _metric(params["resolved_dim"])
            return fields
    return {}


def diagnostic_candidates(namespace, selected=None):
    """Suggest matches by content, never by variable spelling or workflow focus."""
    import spectrochempy as scp

    from .study_project import _fingerprint

    items = [(k, v) for k, v in list(namespace.items())
             if isinstance(k, str) and k.isidentifier() and not k.startswith("_")]
    datasets = selected if selected is not None else {
        k: v for k, v in items if type(v) is scp.NDDataset
    }
    proposals = []
    hashes = {}

    def add(source, obj, method, variable, roles, fields):
        metrics = {k: v for k, v in fields.items() if v is not None}
        if not metrics:
            return
        data = datasets[variable]
        if variable not in hashes:
            hashes[variable] = _fingerprint(data)
        record = {"source": source, "method": method, "variable": variable,
                  "roles": roles, "fingerprint": hashes[variable], "metrics": metrics}
        # Only the short-lived proposal token depends on kernel identities.
        payload = json.dumps([id(obj), id(data), record], sort_keys=True, allow_nan=False)
        proposals.append({**record, "token": hashlib.sha256(payload.encode()).hexdigest()})

    for name, value in items:
        try:
            if type(value) is scp.NDDataset:
                if name in datasets:
                    add(name, value, "Last phase correction", name, ["pk"], _phase(value))
                continue
            if not type(value).__module__.startswith("spectrochempy."):
                continue
            analysis = _analysis(value, scp)
            if analysis is None:
                continue
            method, outputs, fields = analysis
            matches = {}
            for role, output in outputs.items():
                if not isinstance(output, scp.NDDataset):
                    continue
                names = [k for k, data in datasets.items() if data.shape == output.shape]
                if not names:
                    continue
                fingerprint = _fingerprint(output)
                for k in names:
                    if k not in hashes:
                        hashes[k] = _fingerprint(datasets[k])
                    if hashes[k] == fingerprint:
                        matches.setdefault(k, []).append(role)
            for k, roles in matches.items():
                add(name, value, method, k, roles, fields)
        except Exception:
            # Unsupported or unfitted estimators cannot prevent a manual snapshot.
            continue
    return proposals


def confirmed_diagnostics(namespace, selected, tokens):
    """Rebuild the approved subset in the kernel. Never trust metrics from the UI."""
    error = "Diagnostic source or output changed. Review the trial again."
    if (not isinstance(tokens, list) or not tokens or not all(isinstance(t, str) for t in tokens)
            or len(set(tokens)) != len(tokens)):
        raise ValueError(error)
    current = {item["token"]: item for item in diagnostic_candidates(namespace, selected)}
    if any(token not in current for token in tokens):
        raise ValueError(error)
    return [{k: v for k, v in current[token].items() if k != "token"} for token in tokens]
