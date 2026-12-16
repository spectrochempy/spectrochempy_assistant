"""Small, read-only previews for the experimental 1D phase tab."""

import base64
import hashlib
import keyword
import math


def phase_preview(namespace, name, phc0, phc1, pivot=None, expected=None):
    import numpy as np
    import spectrochempy as scp

    if not name.isidentifier() or keyword.iskeyword(name):
        raise ValueError("Choose a spectrum variable")
    spec = namespace.get(name)
    if not isinstance(spec, scp.NDDataset) or spec.ndim != 1 or not spec.is_complex:
        raise ValueError("Run the FFT first. Choose a complex 1D NDDataset.")
    n = spec.size
    if not 16 <= n <= 262144 or spec.x is None or str(spec.x.units) != "ppm":
        raise ValueError("This prototype needs 16 to 262144 points on a ppm axis.")
    x = np.asarray(spec.x.data, dtype=float)
    y = np.asarray(spec.data)
    if (not np.iscomplexobj(y) or np.any(spec.mask) or not np.isfinite(y).all()
            or not np.isfinite(x).all() or not (np.diff(x) < 0).all()):
        raise ValueError("Use finite, unmasked data on a descending ppm axis.")
    if (not spec.meta.phased[-1] or any(float(spec.meta[key][-1]) != 0
            for key in ("phc0", "phc1", "exptc"))):
        raise ValueError("Start with the uncorrected FFT, before any phase adjustment.")
    fingerprint = hashlib.sha256(x.tobytes() + y.tobytes()).hexdigest()
    if expected is not None and fingerprint != expected:
        raise ValueError("The spectrum changed. Reopen the phase tab.")
    peak = int(np.argmax(np.abs(y)))
    if pivot is None and phc1:
        inherited = spec.meta.pivot[-1]
        if spec.meta.get("physical_pivots", [False])[-1]:
            pivot = int(spec.x.loc2index(inherited.to(spec.x.units).magnitude))
        else:
            index = float(getattr(inherited, "magnitude", inherited))
            if not index.is_integer():
                raise ValueError("This phase tool needs a pivot on a sample.")
            pivot = int(index)
    if pivot is None:
        pivot = peak
    if (type(pivot) is not int or not 0 <= pivot < n or
            not all(math.isfinite(v) and abs(v) <= 1e6 for v in (phc0, phc1))):
        raise ValueError("Check phase angles and pivot.")
    corrected = spec.pk(phc0=phc0, phc1=phc1, pivot=pivot)
    values = np.asarray(corrected.data.real, dtype="<f4")
    if not np.isfinite(values).all():
        raise ValueError("Intensity out of range for preview.")
    result = dict(peak=peak, pivot=pivot, fingerprint=fingerprint,
                  trace=base64.b64encode(values.tobytes()).decode("ascii"), axis=None)
    if expected is None:
        result["axis"] = base64.b64encode(x.astype("<f8").tobytes()).decode("ascii")
        result["original"] = base64.b64encode(y.real.astype("<f4").tobytes()).decode("ascii")
    return result


def plot_limits(namespace, reference):
    """Suggest a view of the strongest absolute intensity, in axis order."""
    import numpy as np
    import spectrochempy as scp

    name, _, component = reference.partition(".")
    spec = namespace.get(name)
    if (component not in ("", "real") or not isinstance(spec, scp.NDDataset)
            or spec.ndim != 1 or spec.x is None or str(spec.x.units) != "ppm"
            or not 16 <= spec.size <= 262144):
        raise ValueError("Run the cells first and check that the first spectrum is 1D in ppm.")
    x = np.asarray(spec.x.data, dtype=float)
    y = np.asarray(spec.data)
    if component == "real":
        y = y.real
    if (np.iscomplexobj(y) or not np.isfinite(x).all()
            or not ((np.diff(x) < 0).all() or (np.diff(x) > 0).all())):
        raise ValueError("Choose a real spectrum with a monotonic ppm axis.")
    valid = np.isfinite(y) & ~np.asarray(spec.mask, dtype=bool)
    if not valid.any() or np.ptp(y[valid]) == 0:
        raise ValueError("No distinct peak found in this spectrum.")
    peak = int(np.argmax(np.where(valid, np.abs(y), -np.inf)))
    width = max(12, len(x) // 64)
    left = min(max(0, peak - width // 2), len(x) - 1 - width)
    return dict(peak=float(x[peak]), limits=[float(x[left]), float(x[left + width])])
