import pytest

from scpy_installer.notebook_analysis import analyze


def test_plugin_and_sliced_inputs():
    fits = analyze(["X = source()\ny = reference()", "m = scp.plugin.NewModel(\n n=4)",
                    "with warnings.catch_warnings():\n    _ = m.fit([X[:20], y], y[:20])",
                    "m.plot_scores()"])["fits"]
    assert fits == [dict(simple=False, method="plugin.NewModel", constructor=1, index=2, variable="m", options="n=4",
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


def test_nmr_dataflow_does_not_evaluate_sources_or_expose_paths():
    result = analyze([
        'raw = scp.nmr.read("private/fid")',
        'weighted = raw.sp(ssb=2).sp(dim="y")',
        'spec = scp.nmr.Experiment(weighted).process()',
        '_ = spec.real.T.plot()',
        'spec = other',
        'spec.plot()',
    ])
    assert not result["fits"]
    ops = result["operations"]
    assert [op["parents"] for op in ops] == [[], [0], [1], [2]]
    assert ops[0]["nmr"] and ops[0]["reader"] == "raw"
    assert ops[2]["nmr"] and "process" in ops[2]["calls"]
    assert ops[3]["plots"] == 1
    assert "private" not in repr(result)


def test_trace_groups_mcrals_and_indirect_plots_without_guessing_across_rebindings():
    data = analyze([
        'X = scp.read("chrom.mat")',
        'm = scp.MCRALS(max_iter=100, constraints=dynamic(), label="secret")',
        'm.fit(X, guess)',
        'profiles = m.C.T',
        'scp.multiplot([profiles, m.St])',
        'profiles = None',
        'profiles.plot()',
        'def unused():\n    m.St.plot()',
    ])
    assert data["fits"][0]["options"] == "max_iter=100"
    assert "secret" not in repr(data)
    assert [op["parents"] for op in data["operations"]] == [[], [], [0, 1], [2], [2, 3]]
    assert data["operations"][-1]["plots"] == 1


def test_pipeline_reports_stages_and_keeps_nested_options_separate():
    data = analyze([
        'p = scp.Pipeline([("scale", scp.AutoscaleTransformer()), '
        '("pls", scp.PLSRegression(n_components=5))])',
        'p.fit(X_cal, y_cal)',
        'r = p.evaluate(X_test, y_test)',
        'scp.plot_parity(r.observed, r.predictions)',
    ])
    assert data["fits"][0]["stages"] == ["AutoscaleTransformer", "PLSRegression"]
    assert "options" not in data["fits"][0]
    assert data["operations"][-1]["parents"] == [2]


def test_trace_ignores_plain_python_and_unparseable_boundaries():
    assert not analyze(['x = other.read("x")', 'x.plot()'])["operations"]
    assert len(analyze(['X=scp.read("x")', '%reset', 'X.plot()'])["operations"]) == 1


def test_track_mask_and_chained_calls_in_source_order():
    result = analyze([
        'X = scp.nmr.read("fid")',
        'X[:, 50:80] = scp.MASKED',
        'X = scp.nmr.Experiment(X.sp()).process()',
        'deferred = lambda: X.plot()',
        'X.plot()',
    ])
    ops = result["operations"]
    assert [op["index"] for op in ops] == [0, 1, 2, 4]
    assert [op["parents"] for op in ops] == [[], [0], [1], [2]]
    assert ops[1]["calls"] == ["mask"]
    assert ops[2]["calls"] == ["sp", "Experiment", "process"]
