"""Study context is live, scoped, and never claims selection loads data."""

import asyncio
import json
from types import SimpleNamespace

import pytest

from scpy_installer import assistant_service
from scpy_installer.active_context import ActiveContextService
from scpy_installer.assistant_service import StudyService
from scpy_installer.guide_service import GuideService
from scpy_installer.study_files import create_study_files


@pytest.fixture
def context(tmp_path):
    root = tmp_path / "installation"
    workspace = root / "workspace"
    workspace.mkdir(parents=True)
    (root / ".spectrochempy-workspace.json").write_text(
        json.dumps(
            {
                "kind": "spectrochempy-workspace-prototype-v1",
                "id": "a" * 32,
                "root": str(root),
                "status": "ready",
            }
        )
    )
    create_study_files(workspace, "NMR", [], language="fr")
    service = ActiveContextService(GuideService(StudyService(workspace)))
    snapshot = {
        "study": "studies/nmr",
        "guides": [],
        "selected_dataset": {"path": "studies/nmr/data/fid"},
        "dataset_variable": "fid",
        "kernel": {
            "id": "kernel-one",
            "status": "idle",
            "objects": [{"name": "fid", "identity": "123"}],
        },
    }
    snapshot["notebook"] = service.guides.studies.list()["studies"][0]["notebook"]
    for id in ["nmr-open", "nmr-fid1d"]:
        _, guide, _ = service.guides._guide(id)
        snapshot["guides"].append(
            {"id": id, "steps": [{"enabled": True, "text": s} for s in guide["steps"]]}
        )
    return service, snapshot


def test_multiple_guides_and_edits_accompany_selected_dataset(context):
    service, snapshot = context
    snapshot["guides"][1]["steps"][0] = {"enabled": False, "text": "Do not reload the raw FID"}
    result = service.assemble("studies/nmr", snapshot)
    assert [g["id"] for g in result["guides"]] == ["nmr-open", "nmr-fid1d"]
    assert not result["guides"][1]["steps"][0]["enabled"]
    assert result["dataset_variable"] == "fid" and result["kernel"]["id"] == "kernel-one"
    assert result["selected_dataset"]["loaded"] == "not_established_by_selection"
    assert result["language"] == "fr" and result["notebook_verbosity"].startswith("minimal")


def test_changed_kernel_cannot_reuse_remembered_variable(context):
    service, snapshot = context
    snapshot["kernel"] = {"id": "kernel-two", "status": "idle", "objects": []}
    with pytest.raises(ValueError, match="no longer present"):
        service.assemble("studies/nmr", snapshot)


@pytest.mark.parametrize(
    "change", ["wrong-study", "wrong-notebook", "duplicate", "bad-step", "traversal"]
)
def test_mismatched_or_invalid_selection_is_rejected(context, change):
    service, snapshot = context
    if change == "wrong-study":
        snapshot["study"] = "studies/another"
    if change == "wrong-notebook":
        snapshot["notebook"] = "studies/another/a.ipynb"
    if change == "duplicate":
        snapshot["guides"].append(snapshot["guides"][0])
    if change == "bad-step":
        snapshot["guides"][0]["steps"][0]["enabled"] = "true"
    if change == "traversal":
        snapshot["selected_dataset"]["path"] = "../private"
    with pytest.raises(ValueError):
        service.assemble("studies/nmr", snapshot)










def saved_request(snapshot, revision=0, sequence=1, writer="11111111-1111-4111-8111-111111111111"):
    return {**snapshot, "revision": revision, "sequence": sequence, "writer": writer}


def test_saved_context_survives_new_service_without_storing_kernel(context):
    service, snapshot = context
    snapshot["guides"][1]["steps"][0] = {"enabled": False, "text": "Reuse raw; do not reread"}
    first = service.save_context("studies/nmr", saved_request(snapshot))
    assert first["revision"] == 1
    restarted = ActiveContextService(service.guides)
    restored = restarted.read_saved("studies/nmr")
    assert restored["guides"][1]["steps"][0] == snapshot["guides"][1]["steps"][0]
    assert restored["selected_dataset"] == snapshot["selected_dataset"]
    assert "kernel" not in restored and "dataset_variable" not in restored
    other = service.guides.studies.create({"title": "Other", "language": "en"})
    assert restarted.read_saved(other["folder"])["guides"] == []


def test_context_out_of_order_requests_and_other_browser_conflict(context):
    from scpy_installer.active_context import ContextConflict

    service, snapshot = context
    latest = saved_request(snapshot, sequence=2)
    latest["selected_dataset"] = {"path": "studies/nmr/data/second"}
    service.save_context("studies/nmr", latest)
    assert (
        service.save_context("studies/nmr", saved_request(snapshot))["selected_dataset"]
        == latest["selected_dataset"]
    )
    second_writer = "22222222-2222-4222-8222-222222222222"
    with pytest.raises(ContextConflict):
        service.save_context("studies/nmr", saved_request(snapshot, writer=second_writer))
    service.save_context("studies/nmr", saved_request(snapshot, revision=1, writer=second_writer))
    with pytest.raises(ContextConflict):
        service.save_context("studies/nmr", saved_request(snapshot, revision=1, sequence=3))


def test_corrupt_or_linked_saved_context_is_never_overwritten(context, tmp_path):
    service, snapshot = context
    path = service.guides._study("studies/nmr") / "assistant-context.local.json"
    path.write_text("unique malformed content")
    with pytest.raises(ValueError):
        service.save_context("studies/nmr", saved_request(snapshot))
    assert path.read_text() == "unique malformed content"
    path.unlink()
    original = tmp_path / "original"
    original.write_text("original measurement")
    path.symlink_to(original)
    with pytest.raises(ValueError, match="inside the study"):
        service.save_context("studies/nmr", saved_request(snapshot))
    assert original.read_text() == "original measurement"


def test_ambiguous_live_datasets_are_context_not_a_forced_selection(context):
    service, snapshot = context
    snapshot["dataset_variable"] = None
    snapshot["kernel"]["objects"].append({"name": "spectrum", "identity": "456"})
    snapshot["kernel"]["matches"] = ["fid", "spectrum"]
    result = service.assemble("studies/nmr", snapshot)
    assert result["dataset_variable"] is None
    assert result["dataset_selection"] == {"status": "ambiguous", "candidates": ["fid", "spectrum"]}


def test_multiple_adaptations_keep_their_distinct_shared_guidance(context):
    service, snapshot = context
    study = "studies/nmr"
    for index, identifier in enumerate(["nmr-open", "nmr-fid1d"]):
        service.guides.adapt(identifier, study)
        _, adapted = service.guides._copy_path(service.guides._study(study), identifier)
        (adapted.parent / "COMMON.md").write_text(f"Unique acquisition calibration {index}")
    _, bundled, bundled_path = service.guides._guide("general-import")
    snapshot["guides"].append(
        {
            "id": "general-import",
            "steps": [{"text": text, "enabled": True} for text in bundled["steps"]],
        }
    )
    result = service.assemble(study, snapshot)
    for index, guide in enumerate(result["guides"][:2]):
        assert guide["adaptation"]["shared_guidance"] == f"Unique acquisition calibration {index}"
        assert guide["adaptation"]["common_path"].endswith(f"/{guide['id']}/COMMON.md")
        assert guide["adaptation"]["guide_path"].endswith(f"/{guide['id']}/guide.md")
    assert result["shared_guidance"] == (service.guides.assets / "COMMON.md").read_text(encoding="utf-8")
    assert result["guides"][2]["adaptation"] is None
    assert result["guides"][2]["guide"] == bundled_path.read_text(encoding="utf-8")


@pytest.mark.parametrize("absolute", [False, True])
def test_saved_context_exposes_the_explicit_verified_nmr_target(context, monkeypatch, absolute):
    service, snapshot = context
    study = snapshot["study"]
    selected = snapshot["selected_dataset"]["path"]
    acquisition = service.guides.studies.workspace / selected
    acquisition.touch()

    def version(name):
        assert name == "spectrochempy-nmr"
        return "0.1.0"

    monkeypatch.setattr(assistant_service.metadata, "version", version)
    if absolute:
        selected = str(acquisition)
        snapshot["selected_dataset"]["path"] = selected
    service.save_context(study, saved_request(snapshot))
    assert service.describe_saved_context(study)["nmr_target"] is None
    (acquisition.parent / "acqus").touch()
    result = service.describe_saved_context(study)
    assert result["nmr_target"] == {"path": selected, "acquisition": "fid"}
    assert "nmr_target" not in service.read_saved(study)
    assert "kernel" not in result


def test_nmr_focus_keeps_edited_steps_and_restores_without_kernel(context):
    service, snapshot = context
    study = snapshot["study"]
    processing = snapshot["guides"][1]
    processing["target"] = "phase"
    processing["steps"][0] = {"enabled": False, "text": "My edited import"}
    service.guides.adapt("nmr-fid1d", study)
    _, document = service.guides._copy_path(service.guides._study(study), "nmr-fid1d")
    document.write_text("Use my reference spectrum.", encoding="utf-8")
    service.save_context(study, saved_request(snapshot))

    restored = ActiveContextService(service.guides).read_saved(study)
    assert restored["guides"][1]["target"] == "phase"
    assert restored["guides"][1]["steps"] == processing["steps"]
    assert "kernel" not in restored
    snapshot.update(guides=restored["guides"], kernel=None, dataset_variable=None)
    context = service.assemble(study, snapshot)
    assert context["kernel"] is None
    assert context["guides"][1]["guide"] == "Use my reference spectrum."
    assert context["guides"][1]["target_details"] == service.guides.list()["workflows"]["1D NMR"]["phase"]
    assert context["selected_dataset"]["path"] == snapshot["selected_dataset"]["path"]
    assert context["selected_dataset"]["loaded"] == "not_established_by_selection"
    assert document.read_text(encoding="utf-8") == "Use my reference spectrum."


@pytest.mark.parametrize("targets", [("phase", None), (None, "bad"), ("read", "phase"), ([], None)])
def test_invalid_or_multiple_targets_cannot_replace_saved_context(context, targets):
    service, snapshot = context
    study = snapshot["study"]
    saved = service.save_context(study, saved_request(snapshot))
    for guide, target in zip(snapshot["guides"], targets, strict=True):
        guide["target"] = target
    with pytest.raises(ValueError, match="target"):
        service.save_context(study, saved_request(snapshot, revision=1, sequence=2))
    assert service.read_saved(study) == saved


@pytest.mark.parametrize("name,method", [("MCR-ALS", "mcr"), ("PLS", "pls"), ("PCA", "pca")])
def test_analysis_workflow_focus_round_trip(context, name, method):
    service, snapshot = context
    study = snapshot["study"]
    workflows = service.guides.list()["workflows"]
    keys = [key for steps in workflows.values() for key in steps]
    assert len(keys) == len(set(keys))
    guide_id = f"general-{method}"
    _, guide, _ = service.guides._guide(guide_id)
    steps = [{"enabled": True, "text": text} for text in guide["steps"]]
    assert len(workflows[name]) == len(steps)
    for key, target in workflows[name].items():
        assert target["guide"] == guide_id
        snapshot["guides"] = [{"id": guide_id, "steps": steps, "target": key}]
        assert service.assemble(study, snapshot)["guides"][0]["target_details"] == target
    service.save_context(study, saved_request(snapshot))
    restored = ActiveContextService(service.guides).read_saved(study)["guides"][0]
    assert restored["target"] == snapshot["guides"][0]["target"]
    assert restored["steps"] == steps


def test_repeated_methods_and_custom_step_restore_independently(context):
    service, snapshot = context
    study = snapshot["study"]
    instance = "734ef55d-c785-433a-90d5-b92dc59fdbda"
    snapshot["guides"] = [
        {"id": identifier, "steps": [{"enabled": True, "text": text}]}
        for identifier, text in [
            ("general-pca", "First PCA"), ("general-pls", "Validate"),
            ("general-pca", "Repeat PCA"), ("custom", "Try SIMPLISMA"),
        ]
    ]
    snapshot["guides"][2]["instance"] = instance
    snapshot["guides"][3]["target"] = "step-0"
    service.save_context(study, saved_request(snapshot))
    restored = ActiveContextService(service.guides).read_saved(study)
    assert restored["guides"][2]["instance"] == instance
    snapshot["guides"] = restored["guides"]
    result = service.assemble(study, snapshot)["guides"]
    assert result[0]["steps"] != result[2]["steps"]
    assert result[3]["target_details"]["label"] == "Try SIMPLISMA"
    assert result[3]["adaptation"] is None
    snapshot["guides"][1]["instance"] = instance
    with pytest.raises(ValueError, match="repeated"):
        service.assemble(study, snapshot)


@pytest.mark.parametrize("target,enabled", [("step-1", True), ("step-0", False), ("phase", True)])
def test_custom_focus_must_refer_to_an_enabled_step(context, target, enabled):
    service, snapshot = context
    snapshot["guides"] = [{"id": "custom", "target": target, "steps": [{"enabled": enabled, "text": "Test"}]}]
    with pytest.raises(ValueError, match="target"):
        service.assemble(snapshot["study"], snapshot)


def test_step_marks_persist_independently_of_focus(context):
    service, snapshot = context
    guide = snapshot["guides"][0]
    guide.update(target="read", progress={"inspect": "done", "step-0": "skipped"})
    service.save_context("studies/nmr", saved_request(snapshot))
    restored = ActiveContextService(service.guides).read_saved("studies/nmr")["guides"][0]
    assert restored["progress"] == guide["progress"]
    assert restored["target"] == "read"
    for invalid in [{"phase": "done"}, {"step-99": "skipped"}, {"inspect": "verified"}, []]:
        guide["progress"] = invalid
        with pytest.raises(ValueError, match="progress"):
            service.assemble("studies/nmr", snapshot)


def test_cell_bookmarks_persist_without_focus_or_progress(context):
    service, snapshot = context
    guide = snapshot["guides"][0]
    guide["cell_links"] = {"inspect": ["abc-123", "manual_note"], "step-0": ["abc-123"]}
    service.save_context("studies/nmr", saved_request(snapshot))
    restored = ActiveContextService(service.guides).read_saved("studies/nmr")["guides"][0]
    assert restored["cell_links"] == guide["cell_links"]
    assert "progress" not in restored
    for invalid in [[], {"step-99": ["a"]}, {"phase": ["b"]}, {"inspect": []},
                    {"inspect": ["a", "a"]}, {"inspect": ["../path"]}, {"inspect": "abc"},
                    {"inspect": [str(i) for i in range(33)]}]:
        guide["cell_links"] = invalid
        with pytest.raises(ValueError, match="cell links"):
            service.assemble("studies/nmr", snapshot)


def test_suggestions_store_only_bounded_dismissal_keys(context):
    service, snapshot = context
    value = saved_request(snapshot)
    value["ignored_suggestions"] = ["f" * 64]
    service.save_context("studies/nmr", value)
    assert service.read_saved("studies/nmr")["ignored_suggestions"] == ["f" * 64]
    for invalid in [None, "x", ["pca.fit(X)"], ["f" * 64] * 257]:
        with pytest.raises(ValueError, match="ignored suggestions"):
            service._persistent("studies/nmr", {"ignored_suggestions": invalid})


def test_custom_method_name_survives_context_and_invalid_labels_are_refused(context):
    service, snapshot = context
    guide = {"id": "custom", "title": "PCA infrarouge", "steps": [{"enabled": True, "text": "Fit"}]}
    snapshot["guides"] = [guide]
    assert service.assemble("studies/nmr", snapshot)["guides"][0]["title"] == "PCA infrarouge"
    for title in ("", "a\nb", "x" * 121, None):
        guide["title"] = title
        with pytest.raises(ValueError):
            service.assemble("studies/nmr", snapshot)


@pytest.mark.parametrize("flag", [True, False, "true", None])
def test_generated_fit_requires_explicit_opt_in(context, flag):
    service, snapshot = context
    step = {"enabled": True, "text": "Fit 1 · PCA on X", "generated_fit": flag}
    snapshot["guides"] = [{"id": "custom", "steps": [step]}]
    saved = service.assemble("studies/nmr", snapshot)["guides"][0]["steps"][0]
    assert saved.get("generated_fit", False) is (flag is True)


def test_saved_automatic_linking_preferences(context):
    service, snapshot = context
    value = saved_request(snapshot)
    value.update(manual_workflow=True, excluded_cells=["first", "cell-2"])
    service.save_context("studies/nmr", value)
    restored = ActiveContextService(service.guides).read_saved("studies/nmr")
    assert restored["manual_workflow"] is True
    assert restored["excluded_cells"] == ["first", "cell-2"]
    for invalid in [{"manual_workflow": "false"}, {"excluded_cells": ["x.py"]},
                    {"excluded_cells": ["x"] * 257}]:
        with pytest.raises(ValueError, match="workflow preferences"):
            service._persistent("studies/nmr", invalid)
