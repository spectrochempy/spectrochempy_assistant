import pytest

from scpy_installer.notebook_analysis import analyze


def test_plugin_and_sliced_inputs():
    fits = analyze(["X = source()\ny = reference()", "m = scp.plugin.NewModel(\n n=4)",
                    "with warnings.catch_warnings():\n    _ = m.fit([X[:20], y], y[:20])",
                    "m.plot_scores()"])["fits"]
    assert fits == [dict(simple=False, method="plugin.NewModel", constructor=1, index=2, variable="m",
                         inputs=[("X", 0), ("y", 0)], inspect=[3], result_only=False)]


def test_rebindings_and_chained_calls():
    fits = analyze(["model = scp.PLS()", "model = other\nmodel.fit(X)",
                    "opt = scp.Optimize(model=f()).fit(data).result",
                    "m = scp.New()\nm.fit(X)\nm = None",
                    "def unused():\n    scp.Other().fit(X)"])["fits"]
    assert [(f["variable"], f["result_only"]) for f in fits] == [("opt", True), (None, False)]
    with pytest.raises(ValueError):
        analyze(["x" * 64001])


def test_latest_in_cell_and_invalidation():
    fits = analyze(["X -= X.min()", "m=scp.PCA(); m.fit(X); m.fit(Y)",
                    "import other as m", "m.fit(X)"])["fits"]
    assert [f["variable"] for f in fits] == [None, "m"]
    assert fits[0]["inputs"] == [("X", 0)]


def test_summary_uses_public_parameters_and_limits_values():
    from types import SimpleNamespace
    from scpy_installer.notebook_analysis import summary

    class TestModel:
        __module__ = "spectrochempy_plugin.example"
        result = SimpleNamespace(estimator="NewModel", parameters={"n_components": .999},
                                 diagnostics={"n_components": 4, "bad": float("nan")},
                                 outputs={"scores": SimpleNamespace(shape=(20, 4))})

        def get_params(self):
            return {"mode": "first", "api_key": "private", "source": "/private/file"}

    text = summary(TestModel(), False)
    assert "mode = first" in text and "scores = shape (20, 4)" in text
    assert "n_components = 0.999" in text and "n_components = 4" in text
    assert "private" not in text and "bad" not in text
    assert not summary(object(), False)


def test_masked_values_are_never_reported_as_observations():
    from types import SimpleNamespace
    from scpy_installer.notebook_analysis import _compact

    item = SimpleNamespace(is_masked=True, size=3, shape=(3,), units="mm",
                           data=SimpleNamespace(tolist=lambda: [1., 999., 3.]))
    assert _compact(item) == "masked · shape (3,) mm"
