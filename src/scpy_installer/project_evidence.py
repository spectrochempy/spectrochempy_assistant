"""Publish only the recorded references needed to inspect Project evidence."""

import re

PAGE_SIZE = 20
KINDS = {"trial": "trials", "decision": "decisions"}


def _matches(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _digest(value):
    if not _matches(value, r"[a-f0-9]{64}"):
        raise ValueError("Invalid Project evidence digest.")
    return value


def _references(values):
    if not isinstance(values, dict) or any(
        len(key) > 255 or not all(part.isidentifier() for part in key.split("/"))
        for key in values
    ):
        raise ValueError("Invalid Project dataset references.")
    return {key: _digest(value) for key, value in values.items()}


def _record_references(record, digest_key):
    return {
        "archive_sha256": _digest(record.get(digest_key)),
        "inputs": _references(record.get("inputs")),
        "outputs": _references(record.get("outputs")),
    }


def _record_id(value, kind):
    prefix = "decision_" if kind == "decision" else ""
    return _matches(value, prefix + r"[a-f0-9]{32}")


def _summary(record, kind):
    if not isinstance(record, dict) or not _record_id(record.get("id"), kind):
        raise ValueError("Invalid Project record identifier.")
    if kind == "trial":
        return {"id": record["id"], "archive_sha256": _digest(record.get("sha256"))}
    revision = record.get("revision")
    status = record.get("status")
    if type(revision) is not int or revision < 1 or status not in ("provisional", "confirmed"):
        raise ValueError("Invalid Project decision revision.")
    return {"id": record["id"], "revision": revision, "status": status}


def _detail(record, kind):
    summary = _summary(record, kind)
    if kind == "trial":
        return {**summary, **_record_references(record, "sha256")}
    options = ("option_1", "option_2")
    selection = record.get("selection")
    evidence = record.get("evidence")
    if (not isinstance(selection, dict) or selection.get("decision_id") != summary["id"]
            or selection.get("option_id") not in options or not isinstance(evidence, dict)
            or set(evidence) != set(options)):
        raise ValueError("Invalid Project decision evidence.")
    references = {}
    for option in options:
        entry = evidence[option]
        if not isinstance(entry, dict) or not _record_id(entry.get("trial_id"), "trial"):
            raise ValueError("Invalid Project decision trial identifier.")
        references[option] = {"trial_id": entry["trial_id"], **_record_references(entry, "archive_sha256")}
    return {**summary, "selected_option": selection["option_id"], "evidence": references}


def _records(project, kind):
    records = project.get(KINDS[kind], [])
    if not isinstance(records, list):
        raise TypeError("Invalid Project record index.")
    latest = {}
    for record in reversed(records):
        item = _summary(record, kind)
        previous = latest.get(item["id"])
        if previous is None:
            latest[item["id"]] = record
        elif kind == "trial" or previous["revision"] <= item["revision"]:
            raise ValueError("Ambiguous Project record revision.")
    return list(latest.values())


def _page(records, kind, offset):
    end = offset + PAGE_SIZE
    return {"records": [_summary(record, kind) for record in records[offset:end]],
            "total": len(records), "next_offset": end if end < len(records) else None}


def project_summary(project, revision):
    if project is None:
        return {"status": "no_project", "project_revision": None}
    if not isinstance(project, dict) or not revision:
        return {"status": "invalid_project", "project_revision": None}
    try:
        return {"status": "ok", "project_revision": revision,
                **{plural: _page(_records(project, kind), kind, 0) for kind, plural in KINDS.items()}}
    except (TypeError, ValueError):
        return {"status": "invalid_project", "project_revision": None}


def read_project_record(project, revision, request):
    kind, identifier = request.get("kind"), request.get("record_id")
    expected, offset = request.get("project_revision"), request.get("offset", 0)
    if not isinstance(kind, str) or kind not in KINDS or type(offset) is not int or offset < 0:
        raise ValueError("Choose a Project record kind and a non-negative offset.")
    if identifier is not None and (offset or not _record_id(identifier, kind)):
        raise ValueError("Choose an exact Project record identifier without an offset.")
    if expected is not None:
        _digest(expected)
        if expected != revision:
            return {"status": "revision_conflict", "project_revision": revision}
    elif identifier is not None or offset:
        raise ValueError("Read the Project revision before selecting a record or page.")
    if project is None:
        return {"status": "no_project", "project_revision": None}
    if not isinstance(project, dict) or not revision:
        return {"status": "invalid_project", "project_revision": None}
    try:
        records = _records(project, kind)
    except (TypeError, ValueError):
        return {"status": "invalid_project", "project_revision": None}
    result = {"status": "ok", "kind": kind, "project_revision": revision}
    if identifier is None:
        return {**result, **_page(records, kind, offset)}
    for record in records:
        if record["id"] == identifier:
            return {**result, "record": _detail(record, kind)}
    return {**result, "status": "record_not_found"}
