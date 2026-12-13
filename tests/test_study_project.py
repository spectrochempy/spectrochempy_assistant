"""Run native integration checks in a scientific environment with unittest."""

import json
import tempfile
import unittest
from pathlib import Path

from scpy_installer.study_files import create_study_files
from scpy_installer.study_project import project_action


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
        trial = {"inputs": ["v001_X"], "parameters": "3 components",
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
        self.assertEqual(saved["inputs"], {"v001_X": first["datasets"]["v001_X"]["fingerprint"]})
        self.assertEqual(saved["outputs"], {"run_001/X": second["datasets"]["run_001/X"]["fingerprint"]})
        notes = self.folder / json.loads(self.original)["notes"]
        self.assertNotIn(saved["id"], notes.read_text())

    def test_trial_rejects_missing_inputs_without_saving(self):
        for trial in [{"inputs": ["unknown"]}, {"parameters": "x"*2001}, {"inputs": "v001_X"}]:
            with self.assertRaises(ValueError):
                self.capture(trial=trial)
        self.assertEqual(self.metadata.read_bytes(), self.original)
        self.assertFalse(any((self.folder / "results").iterdir()))
