"""Optional scientific check in the Dev kernel environment."""

import base64

import pytest

from scpy_installer.phase_preview import phase_preview


def test_phase_preview_matches_public_pk_and_rejects_stale_input():
    np = pytest.importorskip("numpy")
    scp = pytest.importorskip("spectrochempy")
    spec = scp.NDDataset(np.linspace(1, 3, 64) + 2j)
    spec.x = scp.Coord(np.linspace(10, -5, 64), units="ppm")
    spec.meta.phased = [True]
    spec.meta.phc0 = [0 * scp.ur.degree]
    spec.meta.phc1 = [0 * scp.ur.degree]
    spec.meta.exptc = [0]
    spec.meta.pivot = [0]
    ns = {"s": spec}
    original = spec.data.copy()
    initial = phase_preview(ns, "s", 0, 0)
    assert initial["peak"] == 63
    assert np.array_equal(np.frombuffer(base64.b64decode(initial["axis"]), "<f8"), spec.x.data)
    updated = phase_preview(ns, "s", 5.2, -33, 12, initial["fingerprint"])
    assert updated["axis"] is None
    trace = np.frombuffer(base64.b64decode(updated["trace"]), "<f4")
    np.testing.assert_allclose(trace, spec.pk(phc0=5.2, phc1=-33, pivot=12).data.real, rtol=1e-6)
    assert np.array_equal(original, spec.data)
    with pytest.raises(ValueError, match="pivot"):
        phase_preview(ns, "s", 0, 0, 64)
    spec.data[0] += 1
    with pytest.raises(ValueError, match="changed"):
        phase_preview(ns, "s", 0, 0, 12, initial["fingerprint"])


def test_suggested_limits_follow_axis_and_keep_the_peak_near_the_edge():
    np = pytest.importorskip("numpy")
    scp = pytest.importorskip("spectrochempy")
    from scpy_installer.phase_preview import plot_limits

    y = np.zeros(128, dtype=complex)
    y[2] = -12
    y[80] = 23j
    spec = scp.NDDataset(y)
    for sign in (-1, 1):
        spec.x = scp.Coord(sign * np.arange(128.), units="ppm")
        assert plot_limits({"s": spec}, "s.real") == dict(peak=sign * 2, limits=[0, sign * 12])


def test_phase_resume_uses_inherited_pivot_for_first_order():
    np = pytest.importorskip("numpy")
    scp = pytest.importorskip("spectrochempy")
    spec = scp.NDDataset(np.linspace(1, 3, 64) + 2j)
    spec.x = scp.Coord(np.linspace(10, -5, 64), units="ppm")
    spec.meta.phased = [True]
    spec.meta.phc0 = [0 * scp.ur.degree]
    spec.meta.phc1 = [0 * scp.ur.degree]
    spec.meta.exptc = [0]
    spec.meta.pivot = [17]
    result = phase_preview({"s": spec}, "s", 10, -25)
    assert result["pivot"] == 17
    trace = np.frombuffer(base64.b64decode(result["trace"]), "<f4")
    np.testing.assert_allclose(trace, spec.pk(phc0=10, phc1=-25).data.real, rtol=1e-6)
