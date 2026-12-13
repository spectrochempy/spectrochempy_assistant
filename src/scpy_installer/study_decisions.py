"""Researcher decisions about recorded trials. No kernel or Project deserialization."""

import hashlib
import json
import os
import re
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .study_files import KIND


def project_token(project):
    """Cover the trial index too: a decision does not change the archive hash."""
    if not project:
        return None
    data = json.dumps(project, sort_keys=True, allow_nan=False).encode()
    return hashlib.sha256(data).hexdigest()


def _text(payload, key, limit=2000, optional=False):
    value = payload.get(key, "")
    if not isinstance(value, str) or len(value) > limit or (not optional and not value.strip()):
        raise ValueError(f"Check {key} (maximum {limit} characters).")
    return value.strip()


def _evidence(project, trial_ids):
    if (not isinstance(trial_ids, list) or len(trial_ids) != 2 or trial_ids[0] == trial_ids[1]
            or not all(isinstance(t, str) and re.fullmatch("[a-f0-9]{32}", t) for t in trial_ids)):
        raise ValueError("Select two distinct trials.")
    evidence = {}
    for number, trial_id in enumerate(trial_ids, start=1):
        matches = [t for t in project["trials"] if t["id"] == trial_id]
        if len(matches) != 1:
            raise ValueError("Trial missing or ambiguous. Refresh the study.")
        trial = matches[0]
        if not trial["outputs"]:
            raise ValueError("The trial has no saved outputs.")
        diagnostics = trial.get("result_diagnostics", [])
        if not isinstance(diagnostics, list):
            raise ValueError("Invalid trial diagnostics.")
        for match in diagnostics:
            key = match.get("output") if isinstance(match, dict) else None
            if (not isinstance(key, str) or key not in trial["outputs"]
                    or not isinstance(match.get("variable"), str)
                    or project["datasets"].get(key, {}).get("variable") != match["variable"]
                    or match.get("fingerprint") != trial["outputs"][key]):
                raise ValueError("Diagnostic references disagree with the trial outputs.")
        for field in ("inputs", "outputs"):
            for key, fingerprint in trial[field].items():
                if project["datasets"][key]["fingerprint"] != fingerprint:
                    raise ValueError("Trial references disagree with the Project index.")
        evidence[f"option_{number}"] = {
            "trial_id": trial_id, "archive_sha256": trial["sha256"],
            "inputs": trial["inputs"], "outputs": trial["outputs"],
        }
    return evidence


def _revision(project, values):
    evidence = _evidence(project, values.get("trials"))
    labels = values.get("labels")
    if not isinstance(labels, dict) or set(labels) != set(evidence):
        raise ValueError("Name both options.")
    options = {key: {"label": _text(labels, key, 160)} for key in evidence}
    if options["option_1"]["label"] == options["option_2"]["label"]:
        raise ValueError("Give each option a distinct label.")
    selected = values.get("option_id")
    if selected not in ("option_1", "option_2") or values.get("status") not in ("provisional", "confirmed"):
        raise ValueError("Choose an option and status.")
    decision_id = values.get("decision_id")
    revision = 1
    if decision_id is None:
        decision_id = "decision_" + uuid.uuid4().hex
    else:
        history = [d for d in project["decisions"] if d["id"] == decision_id]
        if not history or history[-1]["revision"] != values.get("revision"):
            raise ValueError("Decision changed. Refresh the study.")
        previous = history[-1]
        if previous["evidence"] != evidence or previous["options"] != options:
            raise ValueError("A revision must keep the original alternatives and evidence.")
        revision = previous["revision"] + 1
    # Keep option definitions and the actual selection distinct for ASTRA mapping.
    return {
        "id": decision_id, "revision": revision, "label": _text(values, "label", 160),
        "options": options, "evidence": evidence,
        "selection": {"decision_id": decision_id, "option_id": selected},
        "author": _text(values, "author", 120), "scope": _text(values, "scope", 300),
        "status": values["status"], "justification": _text(values, "justification"),
        "checks": _text(values, "checks", optional=True),
        "saved": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def save_decision(workspace, values):
    """Append one revision using the same publication lock as Project saves."""
    if not isinstance(values, dict) or not isinstance(values.get("study"), str) or not re.fullmatch(
            r"studies/[a-zA-Z0-9][a-zA-Z0-9._-]*", values["study"]):
        raise ValueError("Invalid study.")
    folder = workspace / values["study"]
    metadata = folder / "study.json"
    if folder.resolve(strict=True) != folder or metadata.is_symlink():
        raise ValueError("Invalid study path.")
    lock = folder / ".project-writing"
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError("Project save in progress. Refresh and retry.") from None
    try:
        original = metadata.read_bytes()
        record = json.loads(original)
        if record.get("kind") != KIND or not record.get("id") or record["id"] != values.get("study_id"):
            raise ValueError("Study changed. Refresh before deciding.")
        project = record.get("project")
        if not project or project_token(project) != values.get("token"):
            raise ValueError("Study or decisions changed. Refresh before deciding.")
        history = project.setdefault("decisions", [])
        if not isinstance(history, list):
            raise ValueError("Invalid decision history.")
        history.append(_revision(project, values))
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            path = Path(temp) / "study.json"
            path.write_text(json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                            encoding="utf-8")
            path.chmod(metadata.stat().st_mode & 0o777)
            if metadata.is_symlink() or metadata.read_bytes() != original:
                raise ValueError("Study changed during save. Refresh and retry.")
            os.replace(path, metadata)
        return {"decisions": history, "project_token": project_token(project)}
    finally:
        lock.rmdir()
