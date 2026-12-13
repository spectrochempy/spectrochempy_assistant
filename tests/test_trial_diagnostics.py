"""Public result integration with synthetic data only."""

import json
import tempfile
import unittest
from pathlib import Path

from scpy_installer.study_files import create_study_files
from scpy_installer.study_project import project_action
from scpy_installer.trial_diagnostics import confirmed_diagnostics
from scpy_installer.trial_diagnostics import diagnostic_candidates


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        try:
            import spectrochempy as scp
        except ModuleNotFoundError as error:
            if error.name != "spectrochempy":
                raise
            self.skipTest("Requires SpectroChemPy")
        import numpy as np

        self.scp = scp
        self.x = scp.NDDataset(np.random.default_rng(42).random((20, 8)))
        self.y = scp.NDDataset(np.arange(20.)[:, None])

    def test_pca_snapshot_rechecked_and_separate_from_report(self):
        model = self.scp.PCA(n_components=2).fit(self.x)
        scores = model.scores
        ns = {"scores": scores, "fit": model, "_hidden": model, "other": self.x}
        proposal, = diagnostic_candidates(ns)
        self.assertEqual(proposal["roles"], ["scores"])
        self.assertEqual(proposal["metrics"]["explained_variance_ratio"]["value"],
                         model.explained_variance_ratio.data.tolist())
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            create_study_files(root, "Test", [])
            metadata = root / "studies/test/study.json"
            original = metadata.read_bytes()
            request = dict(workspace=str(root), study="studies/test", study_id=json.loads(original)["id"],
                           notebook="studies/test/test.ipynb", action="save", context_revision=0,
                           variable="scores", identity=str(id(scores)),
                           trial={"diagnostics": "My observation", "diagnostic_tokens": [proposal["token"]]})
            scores.data[0, 0] += 1
            with self.assertRaisesRegex(ValueError, "Diagnostic source"):
                project_action(ns, request)
            self.assertEqual(metadata.read_bytes(), original)
            self.assertEqual(diagnostic_candidates(ns), [])
            ns["scores"] = model.scores
            request["identity"] = str(id(ns["scores"]))
            proposal, = diagnostic_candidates(ns)
            request["trial"]["diagnostic_tokens"] = [proposal["token"]]
            project_action(ns, request)
            trial, = json.loads(metadata.read_text())["project"]["trials"]
            record, = trial["result_diagnostics"]
            self.assertEqual(record["fingerprint"], trial["outputs"][record["output"]])
            self.assertEqual(record["metrics"], proposal["metrics"])
            self.assertNotIn("token", record)
            self.assertEqual(trial["diagnostics"], "My observation")

    def test_equivalent_results_require_a_specific_source_and_one_selected_output(self):
        model = self.scp.PCA(n_components=2).fit(self.x)
        ns = {"first": model.result, "second": model.result, "scores": model.scores, "raw": self.x}
        a, b = diagnostic_candidates(ns)
        self.assertNotEqual(a["token"], b["token"])
        self.assertEqual(a["fingerprint"], b["fingerprint"])
        record, = confirmed_diagnostics(ns, {"scores": ns["scores"]}, [b["token"]])
        self.assertEqual(record["source"], "second")
        for tokens in [[b["token"], b["token"]], ["forged"], [None]]:
            with self.assertRaises(ValueError):
                confirmed_diagnostics(ns, {"scores": ns["scores"]}, tokens)
        with self.assertRaises(ValueError):
            confirmed_diagnostics(ns, {"raw": ns["raw"]}, [a["token"]])

    def test_mcr_preserves_termination_and_does_not_infer_quality(self):
        model = self.scp.MCRALS(max_iter=3)
        model.fit(self.x, self.x[:2])
        result = model.result
        ns = {"result": result, "C": model.C}
        proposal, = diagnostic_candidates(ns)
        self.assertEqual(proposal["metrics"]["n_components"]["value"], 2)
        for key in ("n_iter", "reconstruction_error", "converged", "returned_iteration"):
            if key in result.diagnostics:
                self.assertEqual(proposal["metrics"][key]["value"], result.diagnostics[key])
        result.diagnostics["n_iter"] = 100
        with self.assertRaisesRegex(ValueError, "changed"):
            confirmed_diagnostics(ns, {"C": ns["C"]}, [proposal["token"]])

    def test_component_count_describes_fit_after_configuration_changes(self):
        for model, output in [
            (self.scp.PCA(n_components=2).fit(self.x), "scores"),
            (self.scp.PLSRegression(n_components=2).fit(self.x, self.y), "coef"),
        ]:
            with self.subTest(output=output):
                data = getattr(model, output)
                model.n_components = 3
                ns = {"fit": model, "output": data}
                proposal, = diagnostic_candidates(ns)
                record, = confirmed_diagnostics(ns, {"output": data}, [proposal["token"]])
                for match in (proposal, record):
                    self.assertEqual(match["metrics"]["n_components"]["value"], 2)

    def test_pls_fit_has_no_prediction_error(self):
        model = self.scp.PLSRegression(n_components=2).fit(self.x, self.y)
        proposal, = diagnostic_candidates({"model": model, "coef": model.coef})
        self.assertEqual(proposal["method"], "PLSRegression")
        self.assertNotIn("rmsep", proposal["metrics"])
        self.assertNotIn("r2", proposal["metrics"])

    def test_cv_and_evaluation_keep_distinct_prediction_metrics(self):
        scp = self.scp
        if not hasattr(scp, "RegressionEvaluationResult"):
            self.skipTest("Requires Pipeline.evaluate")
        cv = scp.cross_validate(scp.PLSRegression(n_components=1, scale=False), self.x, self.y, cv=4)
        pipe = scp.Pipeline([("pls", scp.PLSRegression(n_components=1, scale=False))])
        pipe.fit(self.x[:15], self.y[:15])
        evaluation = pipe.evaluate(self.x[15:], self.y[15:])
        for result, output, key, count in [(cv, cv.oof_predictions, "rmsecv", 20),
                                           (evaluation, evaluation.predictions, "rmsep", 5)]:
            p, = diagnostic_candidates({"run": result, "pred": output})
            self.assertEqual(p["metrics"][key]["value"], result.metric(key).values.data.ravel().tolist())
            self.assertEqual(p["metrics"]["n_valid"]["value"], [count])
            self.assertIn("r2", p["metrics"])
            self.assertEqual(diagnostic_candidates({"alone": output}), [])

    def test_phase_uses_last_structured_correction_only(self):
        import numpy as np

        scp = self.scp
        spectrum = scp.NDDataset(np.arange(16) + 1j * np.arange(16))
        if not hasattr(spectrum, "history_entries"):
            self.skipTest("Requires structured history")
        spectrum.x = scp.Coord(np.arange(16.), units="Hz")
        spectrum.meta.phc0 = spectrum.meta.phc1 = [scp.Quantity(0, "degree")]
        spectrum.meta.phased = [True]
        spectrum.meta.pivot = [0.]
        spectrum.meta.exptc = [scp.Quantity(0, "us")]
        output = spectrum.pk(phc0=5.)
        output.annotate("private note")
        proposal, = diagnostic_candidates({"spectrum": output})
        self.assertEqual(proposal["metrics"]["phc0"]["value"], 5.)
        self.assertNotIn("private note", json.dumps(proposal))

        constants = []
        for axis_unit, time_unit in [("Hz", "ms"), ("kHz", "us")]:
            spectrum.x = scp.Coord(np.arange(16.), units=axis_unit)
            phased = spectrum.pk(phc0=5., exptc=scp.Quantity(1, time_unit))
            match, = diagnostic_candidates({"spectrum": phased})
            constant = match["metrics"]["exptc"]
            self.assertAlmostEqual(constant["value"], 0.001)
            self.assertEqual(constant["units"], str(phased.meta.exptc[0].units))
            constants.append(constant)
        self.assertNotEqual(constants[0]["units"], constants[1]["units"])
