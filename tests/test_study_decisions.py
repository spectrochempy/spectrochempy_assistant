"""Append-only study decisions operate without a running notebook or scientific environment."""

import json

import pytest

from scpy_installer.study_decisions import project_token
from scpy_installer.study_decisions import save_decision
from scpy_installer.study_files import create_study_files


@pytest.fixture
def comparison(tmp_path):
    root = tmp_path.resolve()
    create_study_files(root, "Demo", [])
    path = root / "studies/demo/study.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    trials = [
        dict(id=n * 32, sha256=n * 64, inputs={"X": "input"}, outputs={n: "result" + n})
        for n in ("a", "b")
    ]
    project = dict(trials=trials, sha256="b" * 64, datasets={
        "X": {"fingerprint": "input"}, "a": {"fingerprint": "resulta"}, "b": {"fingerprint": "resultb"},
    })
    path.write_text(json.dumps({**record, "project": project}), encoding="utf-8")
    request = dict(study="studies/demo", study_id=record["id"], token=project_token(project),
                   trials=[t["id"] for t in trials], label="Combien de constituants ?",
                   labels={"option_1": "Trois", "option_2": "Quatre"}, option_id="option_1",
                   status="provisional", author="Test", scope="NH₄Y", justification="Comparer les profils",
                   checks="Répéter")
    return root, path, request


def test_revise_keeps_previous_choice_and_trial_evidence(comparison):
    root, path, request = comparison
    old = json.loads(path.read_bytes())
    first = save_decision(root, request)
    original = first["decisions"][0]
    assert original["selection"] == {"decision_id": original["id"], "option_id": "option_1"}
    assert original["evidence"]["option_2"]["outputs"] == {"b": "resultb"}
    assert "default" not in original
    second = save_decision(root, dict(request, decision_id=original["id"], revision=1,
                                      token=first["project_token"], option_id="option_2",
                                      author="Autre", status="confirmed", justification="Nouvel essai"))
    saved = json.loads(path.read_bytes())
    one, two = saved["project"].pop("decisions")
    assert saved == old
    assert one == original
    assert two["revision"] == 2 and two["id"] == one["id"]
    assert two["selection"]["option_id"] == "option_2"
    assert two["evidence"] == one["evidence"]
    assert second["project_token"] != first["project_token"]


def test_concurrent_save_or_redefined_option_rejected(comparison):
    root, path, request = comparison
    first = save_decision(root, request)
    before = path.read_bytes()
    with pytest.raises(ValueError, match="Refresh"):
        save_decision(root, request)
    revision = dict(request, decision_id=first["decisions"][0]["id"], revision=1, token=first["project_token"])
    with pytest.raises(ValueError, match="alternatives"):
        save_decision(root, dict(revision, trials=request["trials"][::-1]))
    with pytest.raises(ValueError, match="Decision changed"):
        save_decision(root, dict(revision, revision=0))
    (path.parent / ".project-writing").mkdir()
    with pytest.raises(ValueError, match="in progress"):
        save_decision(root, revision)
    assert path.read_bytes() == before


@pytest.mark.parametrize("change", [
    {"trials": ["a" * 32] * 2}, {"trials": ["a" * 32, "c" * 32]},
    {"study": "studies/../demo"}, {"study_id": "wrong"}, {"status": "automatic"},
    {"author": ""}, {"option_id": "option_3"}, {"justification": " "}, {"scope": "x" * 301},
    {"labels": {"option_1": "Same", "option_2": "Same"}},
])
def test_bad_request_leaves_metadata_intact(comparison, change):
    root, path, request = comparison
    before = path.read_bytes()
    with pytest.raises(ValueError):
        save_decision(root, {**request, **change})
    assert path.read_bytes() == before
    assert not (path.parent / ".project-writing").exists()


def test_reject_inconsistent_evidence(comparison):
    root, path, request = comparison
    record = json.loads(path.read_bytes())
    record["project"]["datasets"]["X"]["fingerprint"] = "different"
    path.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(ValueError, match="disagree"):
        save_decision(root, dict(request, token=project_token(record["project"])))


@pytest.mark.parametrize("change", [{"output": "b"}, {"variable": "Y"}, {"fingerprint": "old"}])
def test_reject_stale_diagnostic(comparison, change):
    root, path, request = comparison
    record = json.loads(path.read_bytes())
    project = record["project"]
    project["datasets"]["a"]["variable"] = "Xhat"
    project["trials"][0]["result_diagnostics"] = [
        {"output": "a", "variable": "Xhat", "fingerprint": "resulta", **change}
    ]
    path.write_text(json.dumps(record), encoding="utf-8")
    before = path.read_bytes()
    with pytest.raises(ValueError, match="Diagnostic"):
        save_decision(root, dict(request, token=project_token(project)))
    assert path.read_bytes() == before
