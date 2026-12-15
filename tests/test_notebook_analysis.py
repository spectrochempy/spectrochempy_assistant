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


def test_mqmas_alias_calls_keep_both_kernels_and_fits_in_one_cell():
    result = analyze(["inv = scp.nmr.mqmas_inversion\n"
                      "q = inv.build_kernel(x)\nm = inv.build_kernel(y)\n"
                      "solo = inv.fit(x, q, regularization=0.001)\n"
                      "joint = inv.fit(\n    x, q, mas=y, mas_kernel=m)"])
    details = result["operations"][0]["details"]
    assert [d["output"] for d in details] == ["q", "m", "solo", "joint"]
    assert [d["name"] for d in details] == ["inv.build_kernel"] * 2 + ["inv.fit"] * 2
    assert details[2]["arguments"] == "x, q, regularization=0.001"
    assert details[3]["arguments"] == "x, q, mas=y, mas_kernel=m"
    assert (details[3]["start"], details[3]["end"]) == (5, 6)
    assert not result["fits"]  # No estimator identity inferred from a module call.


def test_shared_local_function_links_without_running_or_exporting_the_body():
    data = analyze(["def transfer(t, rf):\n    raise RuntimeError('private')",
                    "a = scp.NDDataset([transfer(t, rf) for t in times])",
                    "b = scp.NDDataset([transfer(200e-6, rf) for rf in fields])",
                    "transfer = other", "c = scp.NDDataset(transfer(t, rf))"])
    first, second, last = data["operations"]
    for op in (first, second):
        call, dataset = op["details"]
        assert call["name"] == "transfer" and call["repeated"]
        assert call["definition"] == {"index": 0, "start": 1, "end": 2}
        assert "repeated" not in dataset
    assert [d["name"] for d in last["details"]] == ["scp.NDDataset"]
    assert "private" not in repr(data)


def test_detailed_calls_are_bounded_and_do_not_leak_strings():
    op = analyze(["x = scp.read('private/path')\n" + "x.plot(title='private')\n" * 100])["operations"][0]
    assert len(op["details"]) == 80 and op["truncated"]
    assert "private" not in repr(op)


def test_organize_cell_keeps_decorators_comments_loops_and_multiline_calls():
    from scpy_installer.notebook_analysis import organize_cell

    source = """import spectrochempy as scp

# use both inputs
@cache
def transfer(x, y):
    return x + y

for x in data:
    if x:
        transfer(
            x, 1
        )
solo = inv.fit(a, b)
joint = inv.fit(
    a, b, mas=c
)
"""
    sections = organize_cell(source)["sections"]
    assert [s["start"] for s in sections] == [1, 3, 8, 13, 14]
    assert [s["title"] for s in sections[-2:]] == ["Fit solo", "Fit joint"]
    assert all(s["split"] for s in sections)


def test_organize_groups_coordinates_and_retains_optional_boundaries():
    from scpy_installer.notebook_analysis import organize_cell

    plan = organize_cell("x=scp.Coord.arange(10)\ny=scp.Coord.arange(11)\na=1; b=2\nX=scp.zeros((2,3))")
    assert [s["start"] for s in plan["sections"]] == [1, 2, 3, 4]
    assert [s["split"] for s in plan["sections"]] == [True, False, False, True]


@pytest.mark.parametrize("source", ["%%time\nx=1", "x=(\n", "x=1; y=2", "from __future__ import annotations\nx=1"])
def test_organize_rejects_unsafe_or_indivisible_code(source):
    from scpy_installer.notebook_analysis import organize_cell

    assert "reason" in organize_cell(source)


def test_organize_points_to_invalid_line_without_echoing_source():
    from scpy_installer.notebook_analysis import organize_cell

    plan = organize_cell("response = inv.mqmas_response(\n    width=900,extra note isn't code\n)")
    assert plan["line"] == 2 and "string" in plan["reason"]
    assert "extra note" not in repr(plan)
    magic = organize_cell("x = 1\n%time x")
    assert magic["line"] == 2 and "IPython" in magic["reason"]


def test_comprehension_binding_shadows_definition_but_first_iterable_does_not():
    ops = analyze(["def transfer(x): return x",
                   "a = scp.NDDataset([transfer(x) for transfer in callbacks])",
                   "b = [transfer(x) for x in transfer(items)]"])["operations"]
    assert [d["name"] for d in ops[0]["details"]] == ["scp.NDDataset"]
    assert [d["definition"]["index"] for d in ops[1]["details"]] == [0, 0]


def test_display_magic_preserves_import_aliases_and_explicit_shadowing():
    data = analyze(["import spectrochempy as sp", "%matplotlib inline",
                    'x = sp.read("example")', "x.plot()"])
    assert [op["calls"] for op in data["operations"]] == [["read"], ["plot"]]
    shadowed = analyze(["scp = unrelated", "%matplotlib inline",
                        'x = scp.read("example")', "x.plot()"])
    assert not shadowed["operations"]
    assert not analyze(["import spectrochempy as sp", "%reset -f", "x = sp.read()"])["operations"]


def test_notebook_plans_keep_positions_and_isolate_invalid_cells():
    from scpy_installer.notebook_analysis import organize_notebook

    plans = organize_notebook(["x=1\ny=2", "x=1\ny = (", "x=1", "x" * 64001, "a=3\nb=4"])["plans"]
    assert plans[0]["sections"][1]["start"] == 2
    assert plans[1]["line"] == 2
    assert "reason" in plans[2] and "reason" in plans[3]
    assert plans[4]["sections"][1]["start"] == 2
    for invalid in ("x", [None], [""] * 1001, ["x" * 60000] * 9):
        with pytest.raises(ValueError):
            organize_notebook(invalid)
