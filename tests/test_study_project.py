"""Run native integration checks in a scientific environment with unittest."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from scpy_installer.study_decisions import save_decision
from scpy_installer.study_files import create_study_files
from scpy_installer.study_project import assignment_evidence
from scpy_installer.study_project import project_action


def assignment_paths(shell, names=None):
    return assignment_evidence(shell, names=names).get("paths", {})


def shell_with(*inputs):
    return SimpleNamespace(history_manager=SimpleNamespace(input_hist_raw=["", *inputs]))


class CellEvidenceTests(unittest.TestCase):
    def test_follow_fit_and_rebindings_in_execution_order(self):
        shell = shell_with("raw = read()", "X = raw.copy()", "model = MCRALS()",
                           "model.fit(X)", "C = model.C", "X = different()",
                           "St = model.St", "C2 = C / X", "print(C)")
        paths = assignment_paths(shell, ["C", "St", "C2", "missing"])
        self.assertEqual({name: [r["execution"] for r in path] for name, path in paths.items()},
                         {"C": [1, 2, 3, 4, 5], "St": [1, 2, 3, 4, 7], "C2": [1, 2, 3, 4, 5, 6, 8]})

    def test_simultaneous_swap_reads_both_previous_bindings(self):
        for swap in ("A, B = B, A", "[A, B] = [B, A]"):
            paths = assignment_paths(shell_with("A = read()", "B = other()", swap), ["A", "B"])
            self.assertEqual([r["execution"] for r in paths["A"]], [2, 3])
            self.assertEqual([r["execution"] for r in paths["B"]], [1, 3])

    def test_same_cell_and_repeated_assignment(self):
        source = "C, St = fit(X)  # essai n°1"
        paths = assignment_paths(shell_with("X = read()", "X = X.copy(); X = X / 2", source + "\n"), ["C", "St"])
        self.assertEqual(paths["C"], paths["St"])
        self.assertEqual([r["execution"] for r in paths["C"]], [1, 2, 3])
        self.assertEqual(paths["C"][-1]["sha256"], hashlib.sha256(source.encode()).hexdigest())

    def test_unsupported_changes_do_not_reuse_stale_assignments(self):
        for latest in ("if False: X = D", "%magic", "X[0] = 4", "X = ", "del X", "X += 1", "exec(code)"):
            self.assertEqual(assignment_paths(shell_with("X = D", latest), ["X"]), {})
        self.assertEqual(assignment_paths(None), {})
        self.assertEqual(assignment_paths(shell_with("X = D", *(["pass"] * 100)), ["X"]), {})


class StudyProjectTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        create_study_files(root, "Study", [])
        self.folder = root / "studies/study"
        self.metadata = self.folder / "study.json"
        self.original = self.metadata.read_bytes()
        self.request = dict(workspace=str(root), study="studies/study",
                            study_id=json.loads(self.original)["id"], notebook="studies/study/study.ipynb",
                            action="save", context_revision=0, variable="X")
        try:
            import spectrochempy as scp
        except ModuleNotFoundError as error:
            if error.name != "spectrochempy":
                raise
            self.skipTest("Requires SpectroChemPy in the scientific environment")
        self.scp = scp
        self.data = scp.NDDataset([1., 2., 3.], name="untouched", units="absorbance")
        self.data.x = scp.Coord([3., 2., 1.], units="cm^-1")
        self.data[1] = scp.MASKED
        self.request["identity"] = str(id(self.data))

    def capture(self, **kwargs):
        return project_action({"X": self.data}, {**self.request, **kwargs})["project"]

    def test_project_evidence_reads_a_long_dataset_key_written_by_project(self):
        from scpy_installer.project_evidence import read_project_record

        variable = "x" * 251
        saved = project_action({variable: self.data}, {**self.request, "variable": variable, "trial": {}})
        record, = saved["project"]["trials"]
        result = read_project_record(saved["project"], saved["project_token"], {
            "kind": "trial", "record_id": record["id"], "project_revision": saved["project_token"],
        })
        self.assertEqual(len(saved["key"]), 256)
        self.assertEqual(result["record"]["outputs"], record["outputs"])

    def test_trial_retains_verified_run_after_history_rotation(self):
        from scpy_installer.study_variants import code_variants

        def store(action, **fields):
            return code_variants(Path(self.request["workspace"]),
                                 {**self.request, "cell": "~", "action": action, **fields})

        revision = store("runs")["revision"]
        for count in range(1, 33):
            cells = [{"id": "c", "source": "X.plot()", "count": count,
                      "outputs": [{"png": "iVBORw0KGgo="}], "analysis": "PCA"}]
            layout = [dict(id="note", type="markdown", source="Trial"), dict(id="c", type="code", source="X.plot()")]
            revision = store("snapshot", revision=revision, cells=cells, layout=layout)["revision"]
            if count == 1:
                selection = {"run": {"index": 0, "revision": revision}}
                project = self.capture(trial=selection)
                trial = project["trials"][0]
        self.assertEqual([v["cells"][0]["count"] for v in store("runs")["versions"]], list(range(3, 33)))
        saved = store("trial_run", trial_id=trial["id"])["version"]["cells"][0]
        self.assertEqual(saved, dict(cells[0], count=1))
        self.assertEqual(store("trial_run", trial_id=trial["id"])["version"]["layout"], layout)
        with self.assertRaisesRegex(ValueError, "Run history changed"):
            self.capture(trial=selection, revision=project["sha256"])
        path = self.folder / "results" / f"run-{trial['id']}.json"
        path.write_text("{}")
        with self.assertRaisesRegex(ValueError, "Saved run changed"):
            store("trial_run", trial_id=trial["id"])

    def restored_trial(self):
        first = self.capture(trial={})
        # Same values under a second key must not imply the same parent.
        second = self.capture(trial={}, revision=first["sha256"])
        shell = shell_with("earlier = restored_v001_X")
        shell.user_ns = {}
        request = {**self.request, "revision": second["sha256"]}
        restore = dict(request, action="restore", key="v001_X")
        name = project_action(shell.user_ns, restore, shell)["variable"]
        shell.history_manager.input_hist_raw.extend([f"Y = {name}.copy()", "Z = Y.copy()"])
        shell.user_ns["Z"] = shell.user_ns[name].copy(deep=True)
        evidence = assignment_evidence(shell, request, ["Z", "earlier"])
        self.assertEqual(evidence["origins"], {"Z": {"v001_X": second["datasets"]["v001_X"]["fingerprint"]}})
        refs = [dict(ref, id=f"cell-{i}") for i, ref in enumerate(evidence["paths"]["Z"])]
        trial = dict(inputs=["v001_X"], cell_paths={"Z": refs}, restored_inputs=evidence["origins"])
        request.update(variable="Z", identity=str(id(shell.user_ns["Z"])), trial=trial)
        return shell, request, name

    def test_distinct_inputs_saved_per_output_in_parallel_assignment(self):
        shell, request, first = self.restored_trial()
        namespace = shell.user_ns
        second = project_action(namespace, dict(request, action="restore", key="v002_X"), shell)["variable"]
        shell.history_manager.input_hist_raw.append(f"A, B = {first}.copy(), {second}.copy()")
        namespace.update(A=namespace[first].copy(deep=True), B=namespace[second].copy(deep=True))
        evidence = assignment_evidence(shell, request, ["A", "B"])
        self.assertEqual({name: list(inputs) for name, inputs in evidence["origins"].items()},
                         {"A": ["v001_X"], "B": ["v002_X"]})
        refs = {name: [dict(path[0], id="pair")] for name, path in evidence["paths"].items()}
        request["variables"] = [dict(variable=n, identity=str(id(namespace[n]))) for n in ("A", "B")]
        request["trial"] = dict(inputs=["v001_X", "v002_X"], cell_paths=refs, restored_inputs=evidence["origins"])
        result = project_action(namespace, request, shell)["project"]
        first_trial, second_trial, child = result["trials"]
        self.assertEqual(child["restored_inputs"], {"A": first_trial["outputs"], "B": second_trial["outputs"]})

    def test_trial_links_only_the_restored_revision(self):
        shell, request, name = self.restored_trial()
        result = project_action(shell.user_ns, request, shell)["project"]
        first, second, child = result["trials"]
        self.assertEqual(child["parent_trials"], {"v001_X": first["id"]})
        self.assertEqual(child["restored_inputs"]["Z"], first["outputs"])
        self.assertNotEqual(first["id"], second["id"])
        reopened = json.loads(self.metadata.read_text(encoding="utf-8"))
        self.assertEqual(reopened["project"]["trials"][-1], child)

    def test_restore_bound_to_session_study_and_object(self):
        shell, request, name = self.restored_trial()
        for other in ({"study_id": "different"}, {"workspace": self.folder}):
            self.assertFalse(assignment_evidence(shell, {**request, **other}, ["Z"])["origins"])
        fresh = shell_with(*shell.history_manager.input_hist_raw[1:])
        self.assertFalse(assignment_evidence(fresh, request, ["Z"])["origins"])
        original = shell.user_ns[name]
        shell.user_ns[name] = original.copy(deep=True)
        with self.assertRaisesRegex(ValueError, "Restored input changed"):
            project_action(shell.user_ns, request, shell)

    def test_changed_restore_rejected_and_declining_input_keeps_cell_links(self):
        shell, request, name = self.restored_trial()
        before = self.metadata.read_bytes()
        shell.user_ns[name].data[0] = 100
        with self.assertRaisesRegex(ValueError, "Restored input changed"):
            project_action(shell.user_ns, request, shell)
        self.assertEqual(self.metadata.read_bytes(), before)
        request["trial"].update(inputs=[], restored_inputs={})
        child = project_action(shell.user_ns, request, shell)["project"]["trials"][-1]
        self.assertNotIn("parent_trials", child)
        self.assertNotIn("restored_inputs", child)
        self.assertIn("Z", child["cell_paths"])

    def test_link_rechecked_at_publish_and_source_never_copied(self):
        shell = shell_with("D = read()", "X = compute(D, secret)", "print(X)")
        refs = [dict(ref, id=f"cell-{i}") for i, ref in enumerate(assignment_paths(shell, ["X"])["X"])]
        request = {**self.request, "trial": {"cell_paths": {"X": [{**r, "source": "secret"} for r in refs]}}}
        for stale in (None, shell_with("D = other()", "X = compute(D, secret)"),
                      shell_with("D = read()", "X = compute(D, secret)", "X = other()")):
            with self.assertRaisesRegex(ValueError, "Cell reference changed"):
                project_action({"X": self.data}, request, stale)
            self.assertEqual(self.metadata.read_bytes(), self.original)
        result = project_action({"X": self.data}, request, shell)
        self.assertEqual(result["project"]["trials"][0]["cell_paths"], {"X": refs})
        self.assertNotIn("secret", self.metadata.read_text(encoding="utf-8"))

    def test_round_trip_with_two_revisions_and_fresh_namespace(self):
        parent = self.scp.Project(name="Original")
        parent.add_dataset(self.data)
        first = self.capture()
        self.assertIs(self.data.parent, parent)
        self.assertEqual(self.data.name, "untouched")
        self.data.data[0] = 9.
        second = self.capture(revision=first["sha256"])
        opened = self.scp.Project.load(self.folder / second["path"])
        self.assertEqual(opened["v001_X"].data[0], 1.)
        self.assertEqual(opened["v002_X"].data[0], 9.)
        self.assertTrue(opened["v001_X"].mask[1])
        self.assertEqual(opened["v001_X"].x.units, self.data.x.units)
        self.assertTrue((opened["v001_X"].x.data == self.data.x.data).all())
        fresh = {"restored_v001_X": "keep"}
        result = project_action(fresh, {**self.request, "revision": second["sha256"],
                                       "action": "restore", "key": "v001_X"})
        self.assertEqual(fresh["restored_v001_X"], "keep")
        self.assertEqual(fresh[result["variable"]].data[0], 1.)
        self.assertIsNone(fresh[result["variable"]].parent)
        self.assertTrue((self.folder / first["path"]).is_file())

    def test_identity_conflicts_and_corruption(self):
        for change in [{"study_id": "wrong"}, {"identity": "wrong"}, {"context_revision": 5}]:
            with self.assertRaises(ValueError):
                self.capture(**change)
        self.assertEqual(self.metadata.read_bytes(), self.original)
        index = self.capture()
        with self.assertRaisesRegex(ValueError, "revision"):
            self.capture()
        path = self.folder / index["path"]
        path.unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            self.capture(revision=index["sha256"])
        path.write_bytes(b"replaced")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.capture(revision=index["sha256"])
        self.assertEqual(json.loads(self.metadata.read_bytes())["project"], index)

    def test_timezone_labels_keep_offsets_without_changing_original(self):
        from datetime import datetime, timedelta, timezone

        dates = [datetime(2026, 12, day, 9, tzinfo=timezone(timedelta(hours=day-1))) for day in (1, 2, 3)]
        self.data.x.labels = dates
        index = self.capture()
        self.assertEqual(self.data.x.labels.flat[0], dates[0])
        fresh = {}
        project_action(fresh, {**self.request, "revision": index["sha256"],
                               "action": "restore", "key": "v001_X"})
        self.assertEqual(fresh["restored_v001_X"].x.labels.flat[0], dates[0])
        self.assertEqual(fresh["restored_v001_X"].x.labels.flat[1].utcoffset(), timedelta(hours=1))

    def test_reject_changed_context_and_preserve_unrelated_files(self):
        record = {"study_id": self.request["study_id"], "revision": 3,
                  "guides": [{"id": "general-pca", "target": "pca-fit"}]}
        (self.folder / "assistant-context.local.json").write_text(json.dumps(record))
        with self.assertRaisesRegex(ValueError, "context changed"):
            self.capture()
        index = self.capture(context_revision=3)
        self.assertEqual(index["datasets"]["v001_X"]["focus"], record["guides"][0])
        previous = self.metadata.read_bytes()
        (self.folder / ".project-writing").mkdir()
        with self.assertRaisesRegex(ValueError, "in progress"):
            self.capture(context_revision=3, revision=index["sha256"])
        self.assertEqual(self.metadata.read_bytes(), previous)
        self.assertEqual(len(list((self.folder / "results").glob("*.pscp"))), 1)

    def test_refuse_redirected_results_and_keep_study_metadata(self):
        results = self.folder / "results"
        self.assertFalse(any(results.iterdir()))
        results.rename(self.folder / "original-results")
        outside = self.folder.parent / "other-study"
        outside.mkdir()
        try:
            results.symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("Cannot create symbolic links here")
        with self.assertRaisesRegex(ValueError, "inside|stay"):
            self.capture()
        self.assertFalse(any(outside.iterdir()))
        self.assertEqual(self.metadata.read_bytes(), self.original)

    def test_grouped_snapshots_coexist_with_flat_keys_and_repeated_names(self):
        flat = self.capture()
        other = self.data.copy(deep=True)
        live = {"C": self.data, "St": other}
        request = {**self.request, "label": "MCR-ALS · 3 constituants",
                   "variables": [{"variable": k, "identity": str(id(v))} for k, v in live.items()]}
        first = project_action(live, {**request, "revision": flat["sha256"]})
        self.assertEqual(first["keys"], ["run_001/C", "run_001/St"])
        self.assertEqual(len(list((self.folder / "results").glob("*.pscp"))), 2)
        other.data[0] = 9.
        second = project_action(live, {**request, "revision": first["project"]["sha256"]})
        index = second["project"]
        opened = self.scp.Project.load(self.folder / index["path"])
        self.assertEqual(opened["run_001"].meta.label, request["label"])
        self.assertEqual(opened["v001_X"].data[0], 1.)
        self.assertEqual(opened["run_001/St"].data[0], 1.)
        self.assertEqual(opened["run_002/St"].data[0], 9.)
        fresh = {}
        project_action(fresh, {**self.request, "action": "restore", "key": "run_001/St",
                               "revision": index["sha256"]})
        self.assertEqual(fresh["restored_run_001_St"].data[0], 1.)

    def test_changed_member_rejects_the_whole_selection(self):
        variables = [{"variable": "C", "identity": str(id(self.data))},
                     {"variable": "St", "identity": "stale"}]
        with self.assertRaisesRegex(ValueError, "changed"):
            project_action({"C": self.data, "St": self.data.copy()},
                           {**self.request, "variables": variables})
        self.assertEqual(self.metadata.read_bytes(), self.original)
        self.assertFalse(any((self.folder / "results").iterdir()))

    def test_trial_retains_input_output_revision_and_exact_focus_after_another_save(self):
        first = self.capture()
        active = {"id": "custom", "instance": "f62c8256-72b8-4f89-9ff6-4933379e139d",
                  "title": "Custom method", "target": "step-1",
                  "steps": [{"text": "Disabled", "enabled": False}, {"text": "Fit", "enabled": True}]}
        context = self.folder / "assistant-context.local.json"
        context.write_text(json.dumps({"study_id": self.request["study_id"], "revision": 1,
                                       "guides": [active]}))
        trial = {"inputs": ["v001_X"], "parameters": "3 components", "diagnostics": "Stopped at 50",
                 "observation": "Épaule à vérifier.\nComparer avec 4."}
        second = self.capture(context_revision=1, revision=first["sha256"], label="Fit", trial=trial)
        context.unlink()
        third = self.capture(revision=second["sha256"])
        saved, = third["trials"]
        self.assertEqual(saved["path"], second["path"])
        self.assertEqual(saved["sha256"], second["sha256"])
        self.assertEqual(saved["workflow"]["step"], "Fit")
        self.assertEqual(saved["workflow"]["instance"], active["instance"])
        self.assertEqual(saved["observation"], trial["observation"])
        self.assertEqual(saved["diagnostics"], trial["diagnostics"])
        self.assertEqual(saved["inputs"], {"v001_X": first["datasets"]["v001_X"]["fingerprint"]})
        self.assertEqual(saved["outputs"], {"run_001/X": second["datasets"]["run_001/X"]["fingerprint"]})
        notes = self.folder / json.loads(self.original)["notes"]
        self.assertNotIn(saved["id"], notes.read_text())

    def test_decision_survives_another_native_project_save(self):
        first = self.capture(trial={"parameters": "3 components"})
        second = project_action({"X": self.data}, dict(self.request, revision=first["sha256"],
                                                       trial={"parameters": "4 components"}))
        project = second["project"]
        old_files = {p.name: p.read_bytes() for p in (self.folder / "results").glob("*.pscp")}
        result = save_decision(self.folder.parent.parent, {
            "study": self.request["study"], "study_id": self.request["study_id"],
            "token": second["project_token"], "trials": [t["id"] for t in project["trials"]],
            "label": "Number of components", "labels": {"option_1": "Three", "option_2": "Four"},
            "status": "provisional", "option_id": "option_1", "author": "Test",
            "scope": "Example", "justification": "Review profiles",
        })
        self.assertEqual(old_files, {p.name: p.read_bytes() for p in (self.folder / "results").glob("*.pscp")})
        third = self.capture(revision=project["sha256"], trial={"parameters": "5 components"})
        self.assertEqual(third["decisions"], result["decisions"])
        self.assertEqual(third["trials"][:2], project["trials"])

    def test_trial_rejects_missing_inputs_without_saving(self):
        for trial in [{"inputs": ["unknown"]}, {"parameters": "x"*2001}, {"inputs": "v001_X"}]:
            with self.assertRaises(ValueError):
                self.capture(trial=trial)
        self.assertEqual(self.metadata.read_bytes(), self.original)
        self.assertFalse(any((self.folder / "results").iterdir()))
