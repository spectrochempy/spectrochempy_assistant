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
