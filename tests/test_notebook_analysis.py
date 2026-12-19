import pytest

from scpy_installer.notebook_analysis import analyze


def test_csv_import_shape_comes_only_from_the_displayed_reader():
    operations = analyze([
        'X = scp.read_csv("input.csv")\nX',
        'scp.csv.read("input.csv", layout="columns")',
        'data = scp.read("input.CSV")\ndata',
        'X = scp.read_csv("input.csv")\nX = X.T\nX',
        'scp.read_csv("input.csv").T',
        'X = scp.read_csv("input.csv")\nother',
        'scp = other',
        'import spectrochempy as sc\nsc.csv.read("input.csv")',
        'from spectrochempy import read_csv as load\nload("input.csv")',
        'sc.arr.read("input.csv")',
    ])["operations"]
    hints = {
        op["index"]: [(call["csv_reader"], call.get("csv_display", False))
                      for call in op["details"] if "csv_reader" in call]
        for op in operations
    }
    assert hints == {
        0: [(True, True)], 1: [(True, True)], 2: [(True, True)],
        3: [(True, False)], 4: [(True, False)], 5: [(True, False)],
        7: [(True, True)], 8: [(True, True)], 9: [],
    }


def test_kinetic_guide_does_not_require_literal_model_arguments():
    operations = analyze([
        'from spectrochempy import ActionMassKinetics as Kinetics',
        'kin = Kinetics(scheme, initials, rates)',
        'Kinetics = external',
        'kin = Kinetics(scheme, initials, rates)',
    ])["operations"]
    assert len(operations) == 1
    call = operations[0]["details"][0]
    assert call["kinetic_model"] is True
    assert "kinetics" not in call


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


def test_step_context_uses_only_simple_kinetic_literals():
    code = """scheme = ("A -> B", "B -> C")
initial = {"A": 5., "B": 0., "C": 0.}
rates = (0.5, 0.05)
kin = scp.ActionMassKinetics(scheme, initial, list(rates))
profiles = kin.integrate(X.y)"""
    def details(source):
        return analyze([source])["operations"][0]["details"]

    assert details(code)[0]["kinetics"] == {
        "reactions": ["A → B", "B → C"], "initial": ["A=5.0", "B=0.0", "C=0.0"],
        "rates": ["0.5", "0.05"],
    }
    assert "kinetics" not in details(code.replace("0.05", "compute()"))[0]
    assert "kinetics" not in details(code.replace("kin =", "initial.clear()\nkin ="))[0]
    assert "private/path" not in str(details(code.replace("A -> B", "private/path")))


def test_step_context_distinguishes_mcr_initialization_and_constraint():
    result = analyze(["import spectrochempy.analysis.constraints as ct",
                      "limit = ct.ModelProfile('C', components=[0, 1, 2], model=kin.fit_to_concentrations)",
                      "model = scp.MCRALS(constraints=[limit])\nmodel.fit(X, profiles.copy())"])
    constraint, fit = result["operations"]
    assert constraint["details"][0]["components"] == ["0", "1", "2"]
    assert fit["details"][0]["constraints"] == ["limit"]
    assert fit["details"][-1]["arguments"] == "X, profiles.copy()"
    assert result["fits"][0]["kinetic_constraint"] is True


@pytest.mark.parametrize(("code", "linked"), [
    ("unused = ct.ModelProfile('C', model=kin.fit_to_concentrations); m = scp.MCRALS(); m.fit(X, C0)", False),
    ("limit = ct.ModelProfile('C', model=kin.fit_to_concentrations); m = scp.MCRALS(constraints=[limit]); m.fit(X, C0)", True),
    ("original = ct.ModelProfile('C', model=kin.fit_to_concentrations)\nlimit = original\nm = scp.MCRALS(constraints=[limit])\nm.fit(X, C0)", True),
    ("limit = ct.ModelProfile('C', model=kin.fit_to_concentrations)\nlimit = other\nm = scp.MCRALS(constraints=[limit])\nm.fit(X, C0)", False),
    ("scp.MCRALS(constraints=[ct.ModelProfile(profile='C', model=kin.fit_to_concentrations)]).fit(X, C0)", True),
    ("scp.MCRALS(constraints=[scp.constraints.ModelProfile('C', components=[0], model=kin.fit_to_concentrations)]).fit(X, C0)", True),
    ("scp.MCRALS(constraints=[ct.ModelProfile('St', model=kin.fit_to_concentrations)]).fit(X, C0)", False),
])
def test_kinetic_constraint_is_linked_to_the_fit_constructor(code, linked):
    [fit] = analyze(["import spectrochempy.analysis.constraints as ct", code])["fits"]
    assert fit.get("kinetic_constraint", False) is linked


def test_coordinate_tip_and_local_title_span():
    source = 'x = scp.Coord(np.linspace(0, 10, 11), units="s")'
    plot = 'x.plot(title="Private plot")'
    data = analyze(["import numpy as np", source, plot, "np = other", source])
    ops = {op["index"]: op["details"] for op in data["operations"]}
    assert ops[1][0]["coordinate_factory"]
    assert not ops[4][0].get("coordinate_factory")
    _, start, end = ops[2][0]["title_span"]
    assert plot[start:end] == '"Private plot"'
    assert "Private plot" not in str(data)


def test_displayed_fft_input_uses_literal_bounds_only():
    reader = "fid = scp.nmr.read('example')\nfid"
    def info(code):
        return analyze([reader, code])["operations"][-1].get("fft_input")

    assert info("n = 8_192\na = fid[:n]\ns = a.fft()\ns") == dict(source="fid", limit=8192, output="s")
    assert info("s = fid[:400].fft()\ns") == dict(source="fid", limit=400, output="s")
    assert info("s = fid.fft()\ns") == dict(source="fid", output="s")
    for expression in ("fid[1:40]", "fid[:n]", "fid[::2]", "fid[:size()]", "fid.em(lb=1)"):
        assert not info(f"s = {expression}.fft()\ns")
    assert not info("s = fid.fft()\nfid")


def test_failure_spans_and_explicit_fft_size():
    result = analyze(["fid = scp.nmr.read('example')\nfid",
                      "taille = 8*1024\nspectre = fid.copy().fft(size=taille)\nspectre",
                      "a, b = read(\n    path\n)\nobj.x = 2\n_ = display(a)"])
    assert result["operations"][-1]["fft_input"] == dict(source="fid", output="spectre", requested=8192)
    assert result["assignments"]["1"] == [[1, 1, ["taille"]], [2, 2, ["spectre"]]]
    assert result["assignments"]["2"] == [[1, 3, ["a", "b"]]]
    for size in ["calculate()", "external", "2**50", "False"]:
        ops = analyze(["fid = scp.nmr.read('data')", f"s = fid.fft(size={size})\ns"])["operations"]
        assert "fft_input" not in ops[-1]


def test_duplicate_plot_input_reports_positions_without_returning_label_text():
    source = '_ = scp.plot_multiple([phase_5.real,phase_5.real], labels=["5°","10°"])'
    result = analyze([source])
    assert "5°" not in str(result)
    detail = result["operations"][0]["details"][0]
    assert detail["duplicate_curve"] == dict(reference="phase_5.real", positions=[1, 2],
                                             spans=[[1, 59, 64], [1, 65, 71]])
    code = "import spectrochempy as s\ns.plot_multiple(datasets=(x,y,x), labels=['a','b','c'])"
    assert analyze([code])["operations"][0]["details"][0]["duplicate_curve"]["positions"] == [1, 3]


@pytest.mark.parametrize("args", [
    "[phase_5.real,phase_10.real], labels=['5°','10°']",
    "[x,x], labels=['a','a']", "[x,x], labels=names", "[x,x], labels=['a']",
    "[f(),f()], labels=['a','b']", "[*xs,x,x], labels=['a','b','c']",
    "[x,x], labels=[a,b]", "[x,x]",
])
def test_ambiguous_or_distinct_plot_inputs_do_not_warn(args):
    assert "duplicate_curve" not in str(analyze([f"scp.plot_multiple({args})"]))


def test_plot_zoom_suggestion_respects_explicit_bounds_and_unknown_options():
    def reference(args):
        return analyze([f"scp.plot_multiple({args})"])["operations"][0]["details"][0].get("zoom_reference")
    assert reference("[a.real,b.real]") == "a.real"
    assert reference("[a,b], xlim=(4.,-1.)") is None
    assert reference("[a,b], **options") is None
    assert reference("[make(),b]") is None


def test_phase_calls_are_separate_and_numeric_only():
    code = "first = s.pk()\nsecond = s.pk(phc0=10., phc1=-15, pivot=0)  # note"
    calls = analyze(["s = scp.read('x')", code])["operations"][-1]["details"]
    first, second = [c["phase_input"] for c in calls]
    assert first["values"] == {}
    assert second["source"] == "s"
    assert second["values"] == {"phc0": 10, "phc1": -15, "pivot": 0}
    assert second["start"] == [2, 9]
    line, start, end = second["spans"]["phc1"]
    assert code.splitlines()[line - 1][start:end] == "-15"
    for args in ["phc0=angle", "phc1=get_angle()", "pivot=1.5", "**options", "inplace=True"]:
        assert "phase_input" not in str(analyze(["s = scp.read('x')", f"s.pk({args})"]))


def test_phase_label_uses_assignment_not_variable_name():
    cells = ["a = spec.pk(phc0=41, phc1=0, pivot=16537)\nb = spec.pk(phc0=10)",
             'scp.plot_multiple([a.real, b.real], labels=["5°", "10°"])']
    hint = analyze(cells)["operations"][-1]["details"][-1]["phase_label"]
    assert hint == dict(variable="a", angle=41, label=5)
    for code in ["a = other", "a = spec.pk(phc0=x)", "a = spec.pk(phc0=41, phc1=2)"]:
        assert "phase_label" not in str(analyze([cells[0], code, cells[1]]))
    for label in ['"41°"', '"401°"', '"sample 5°"', 'name']:
        assert "phase_label" not in str(analyze([cells[0], cells[1].replace('"5°"', label)]))


def test_plot_real_projection_hint_applies_to_default_real_overlays():
    code = 'scp.plot_multiple([reference.real, trial], method="pen")'
    assert analyze([code])["operations"][0]["details"][0]["plot_real_projection"]
    for code in (
        'scp.plot_multiple([reference, trial])',
        'scp.plot_multiple([reference.real, trial], imag=True)',
        'scp.plot_multiple([reference.real, trial], show_complex=True)',
        'scp.plot_multiple([reference.real, trial], **options)',
        'scp.plot_multiple([reference.real, trial], method=method)',
    ):
        assert "plot_real_projection" not in analyze([code])["operations"][0]["details"][0]
