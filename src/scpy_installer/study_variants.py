"""Local code proposals, independent of recorded Project results."""

import ast
import base64
import hashlib
import json
import os
import re
import tempfile
import uuid
from datetime import datetime
from datetime import timezone
from pathlib import Path

from .study_files import study_documents


RUN_LIMIT = 16_000_000
RUN_COUNT = 30


def _validate(entry):
    if not isinstance(entry, dict) or set(entry) != {"before", "proposal", "saved"}:
        raise ValueError("Invalid variant record.")
    for key in ("before", "proposal", "saved"):
        text = entry[key]
        if not isinstance(text, str) or not text.strip() or len(text) > 50000:
            raise ValueError("Check code length and content.")
    if entry["before"] == entry["proposal"]:
        raise ValueError("Edit the code before proposing a variant.")


def _validate_run(entry):
    if (not isinstance(entry, dict) or set(entry) - {"layout"} != {"cells", "saved"}
            or not isinstance(entry["saved"], str) or not isinstance(entry["cells"], list)
            or not 1 <= len(entry["cells"]) <= 256):
        raise ValueError("Invalid run record.")
    for cell in entry["cells"]:
        if (not isinstance(cell, dict) or set(cell) - {"analysis"} != {"id", "source", "count", "outputs"}
                or not isinstance(cell.get("analysis", ""), str) or len(cell.get("analysis", "")) > 8000
                or not isinstance(cell["id"], str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", cell["id"])
                or not isinstance(cell["source"], str) or not 1 <= len(cell["source"]) <= 50000
                or type(cell["count"]) is not int or cell["count"] < 1
                or not isinstance(cell["outputs"], list) or len(cell["outputs"]) > 64):
            raise ValueError("Invalid cell record.")
        for output in cell["outputs"]:
            if (not isinstance(output, dict) or set(output) - {"png", "text"}
                    or not all(isinstance(value, str) for value in output.values())):
                raise ValueError("Only plain text and PNG previews can be archived.")

    if "layout" in entry:
        layout = entry["layout"]
        if not isinstance(layout, list) or not 1 <= len(layout) <= 4096:
            raise ValueError("Invalid run layout.")
        by_id = {}
        for item in layout:
            if (not isinstance(item, dict) or set(item) != {"id", "type", "source"}
                    or not isinstance(item["id"], str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", item["id"])
                    or item["id"] in by_id or item["type"] not in ("code", "markdown", "raw")
                    or not isinstance(item["source"], str)):
                raise ValueError("Invalid notebook cell in run layout.")
            by_id[item["id"]] = item
        executed = set()
        for cell in entry["cells"]:
            item = by_id.get(cell["id"])
            if (not item or item["type"] != "code" or item["source"] != cell["source"]
                    or cell["id"] in executed):
                raise ValueError("Executed cells do not match the notebook version.")
            executed.add(cell["id"])


def _checkpoint(folder, meta, content, version=None):
    """Preserve the live editor, including unsaved edits and outputs, before execution or reorganization."""
    if (not isinstance(content, dict) or content.get("nbformat") != 4
            or not isinstance(content.get("cells"), list)
            or not all(isinstance(cell, dict) and cell.get("cell_type") in ("code", "markdown", "raw")
                       for cell in content["cells"])):
        raise ValueError("Invalid notebook backup.")
    history = folder / "history"
    history.mkdir(exist_ok=True)
    if history.is_symlink() or history.resolve(strict=True) != history:
        raise ValueError("Check the study history folder.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    name = f"before-run-{stamp}-{uuid.uuid4().hex[:12]}.ipynb"
    if version is not None:
        reason = version["reason"]
        if reason not in ("organize", "restore") or not isinstance(version["links"], list):
            raise ValueError("Invalid organization backup.")
        name = f"before-{reason}-{stamp}-{uuid.uuid4().hex[:12]}.json"
        content = {**version, "content": content}
    with tempfile.TemporaryDirectory(dir=history) as temp:
        draft = Path(temp) / "notebook"
        draft.write_text(json.dumps(content, ensure_ascii=False, allow_nan=False, indent=1), encoding="utf-8")
        draft.chmod(0o600)
        if (folder / "study.json").read_bytes() != meta or history.resolve(strict=True) != history:
            raise ValueError("Study changed during backup.")
        os.replace(draft, history / name)
    return {"path": "history/" + name}


def code_variants(workspace, values):
    """Read or append to one cell history. Never open the notebook for writing."""
    if not isinstance(values, dict) or not all(isinstance(values.get(k), str)
                                               for k in ("study", "notebook", "study_id")):
        raise ValueError("Invalid variant request.")
    if not re.fullmatch(r"studies/[a-zA-Z0-9][a-zA-Z0-9._-]*", values["study"]):
        raise ValueError("Invalid study or cell.")
    folder = workspace / values["study"]
    if folder.resolve(strict=True) != folder or (folder / "study.json").is_symlink():
        raise ValueError("Invalid study path.")
    meta = (folder / "study.json").read_bytes()
    record = json.loads(meta)
    notebook = study_documents(folder, record)["notebook"]
    if not record.get("id") or record["id"] != values["study_id"] or values["notebook"] != values["study"] + "/" + notebook:
        raise ValueError("Study changed. Refresh first.")
    if values.get("action") == "trial_run":
        identity = values.get("trial_id")
        if not isinstance(identity, str) or not re.fullmatch(r"[a-f0-9]{32}", identity):
            raise ValueError("Invalid trial ID.")
        trials = record.get("project", {}).get("trials", [])
        trial = next((t for t in trials if t.get("id") == identity), None)
        path = folder / "results" / f"run-{identity}.json"
        if (not trial or not trial.get("run_sha256") or path.resolve() != path
                or not path.is_file() or path.stat().st_size > RUN_LIMIT):
            raise ValueError("Saved run unavailable.")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != trial["run_sha256"]:
            raise ValueError("Saved run changed.")
        entry = json.loads(raw)
        _validate_run(entry)
        return {"version": entry}
    if values.get("action") == "checkpoint":
        return _checkpoint(folder, meta, values.get("content"))
    if values.get("action") in ("save_layout", "layouts", "load_layout"):
        identity = {"study_id": record["id"], "notebook": notebook}
        if values["action"] == "save_layout":
            version = dict(identity, reason=values.get("reason"), links=values.get("links"))
            return _checkpoint(folder, meta, values.get("content"), version)
        history = folder / "history"
        if history.is_symlink() or history.resolve() != history:
            raise ValueError("Check the study history folder.")
        pattern = r"before-(organize|restore)-[0-9]{8}-[0-9]{6}-[a-f0-9]{12}\.json"
        if values["action"] == "layouts":
            return {"versions": sorted((p.name for p in history.glob("before-*.json")
                                        if re.fullmatch(pattern, p.name) and not p.is_symlink()
                                        and p.is_file()), key=lambda n: n.split("-", 2)[2], reverse=True)}
        name = values.get("name")
        if not isinstance(name, str) or not re.fullmatch(pattern, name):
            raise ValueError("Invalid version name.")
        path = history / name
        if path.is_symlink() or not path.is_file() or path.resolve(strict=True) != path:
            raise ValueError("Check the saved version.")
        version = json.loads(path.read_bytes())
        if not isinstance(version, dict) or any(version.get(k) != v for k, v in identity.items()):
            raise ValueError("Version belongs to another notebook.")
        return {"content": version["content"], "links": version["links"]}
    workflow = values.get("action") in ("runs", "snapshot", "run_index") and values.get("cell") == "~"
    if not workflow and (not isinstance(values.get("cell"), str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", values["cell"])):
        raise ValueError("Invalid cell.")
    identity = {key: values[key] for key in ("study_id", "notebook", "cell")}
    runs = values.get("action") in ("runs", "snapshot", "run_index")
    limit = RUN_LIMIT if runs else 4_000_000
    prefix = "runs-" if runs else "variants-"
    path = folder / ("workflow-runs.local.json" if workflow else prefix + values["cell"] + ".local.json")
    if path.is_symlink() or (path.exists() and (not path.is_file() or path.stat().st_size > limit)):
        raise ValueError("Check the local code history file.")
    raw = path.read_bytes() if path.exists() else b""
    history = json.loads(raw) if path.exists() else {**identity, "versions": []}
    # Absolute indices keep MCP references stable as older entries expire.
    offset = history.pop("offset", 0) if runs and isinstance(history, dict) else 0
    if type(offset) is not int or offset < 0:
        raise ValueError("Invalid run history offset.")
    if not isinstance(history, dict) or not isinstance(history.get("versions"), list) or history != {
            **identity, "versions": history["versions"]}:
        raise ValueError("Code history belongs to another study or cell.")
    validate = _validate_run if runs else _validate
    for entry in history["versions"]:
        validate(entry)
        if runs and not workflow and entry["cells"][0]["id"] != values["cell"]:
            raise ValueError("Wrong fit cell.")
    revision = hashlib.sha256(raw).hexdigest()
    if values.get("action") == "run_index":
        if workflow:
            return {"revision": revision, "total": len(history["versions"])}
        # No PNGs or source code in the sidebar response.
        entries = []
        for version in history["versions"]:
            match = re.search(r"\bn_components\s*=\s*([.\d]+)", version["cells"][0]["source"])
            entries.append({"saved": version["saved"], "components": match[1] if match else None})
        return {"entries": entries}
    if values.get("action") in ("list", "runs"):
        return {"versions": history["versions"], "revision": revision, **({"offset": offset} if runs else {})}
    if values.get("action") not in ("append", "snapshot") or revision != values.get("revision"):
        raise ValueError("History changed. Review the variant again.")
    entry = ({"cells": values.get("cells")} if runs else
             {"before": values.get("before"), "proposal": values.get("proposal")})
    if workflow and "layout" in values:
        entry["layout"] = values["layout"]
    entry["saved"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    validate(entry)
    if runs:
        if not workflow and entry["cells"][0]["id"] != values["cell"]:
            raise ValueError("Wrong fit cell.")
        if not workflow and history["versions"] and history["versions"][-1]["cells"] == entry["cells"]:
            return {"revision": revision}
    history["versions"].append(entry)
    if runs:
        # Keep a contiguous recent tail. Never publish an empty archive if
        # the new run alone exceeds the limit.
        history["offset"] = offset + max(0, len(history["versions"]) - RUN_COUNT)
        history["versions"] = history["versions"][-RUN_COUNT:]
    data = json.dumps(history, ensure_ascii=False, indent=None if runs else 2).encode()
    if runs and len(data) > limit and len(history["versions"]) > 1:
        # A compact JSON list separates entries with a comma and one space.
        size = len(data)
        while size > limit and len(history["versions"]) > 1:
            oldest = history["versions"].pop(0)
            previous = history["offset"]
            history["offset"] += 1
            size += len(str(previous + 1)) - len(str(previous))
            size -= len(json.dumps(oldest, ensure_ascii=False).encode()) + 2
        data = json.dumps(history, ensure_ascii=False).encode()
    if len(data) > limit:
        if runs:
            raise ValueError("This run exceeds 16 MB. Earlier runs are unchanged.")
        raise ValueError("This cell's history has reached its size limit.")
    lock = folder / ".project-writing"
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError("Study save in progress. Try again.") from None
    try:
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            draft = Path(temp) / "variant.json"
            draft.write_bytes(data)
            draft.chmod(0o600)
            if (path.is_symlink() or (path.read_bytes() if path.exists() else None) != (raw or None)
                    or (folder / "study.json").read_bytes() != meta):
                raise ValueError("Study changed. Review the variant again.")
            os.replace(draft, path)
    finally:
        lock.rmdir()
    return {"revision": hashlib.sha256(data).hexdigest()}


def _run_id(target, fit, number, entry):
    # Stable across later appends, but never silently select replaced content.
    data = json.dumps([target["study_id"], target["notebook"], entry], sort_keys=True)
    return f"{fit}.{number}.{hashlib.sha256(data.encode()).hexdigest()}"


def _run_summary(target, fit, number, entry):
    return {
        "run_id": _run_id(target, fit, number, entry),
        "scope": "workflow" if fit == "~" else "linked",
        "first_cell_id": entry["cells"][0]["id"],
        "saved": entry["saved"][:64],
        "cell_count": len(entry["cells"]),
        "image_count": sum(bool(o.get("png")) for c in entry["cells"] for o in c["outputs"]),
        "preview": entry["cells"][0]["source"][:160],
    }


def _written_calls(source):
    """Report syntax only. Never resolve a variable, call a function or evaluate a default."""
    if len(source) > 16000:
        return None
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, OverflowError):
        return None
    calls = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, (ast.Name, ast.Attribute)):
            continue
        arguments = [*node.args, *node.keywords]
        calls.append({"call": ast.get_source_segment(source, node.func)[:100],
                      "arguments": [ast.get_source_segment(source, arg)[:100] for arg in arguments[:8]],
                      "truncated": len(arguments) > 8})
        if len(calls) == 4:
            break
    return calls


def _run_cells(entry):
    cells = []
    for index, cell in enumerate(entry["cells"]):
        source = cell["source"]
        cells.append({"cell_index": index, "cell_id": cell["id"], "execution_count": cell["count"],
                      "source_preview": source[:120],
                      **({"analysis": cell["analysis"][:2000]} if "analysis" in cell else {}),
                      "output_count": len(cell["outputs"]),
                      "images": [i for i, out in enumerate(cell["outputs"]) if out.get("png")]})
    return cells


def read_run_history(workspace, target, request):
    """Read only validated, study-bound local notebook displays. No live kernel access."""

    def history(fit):
        archive = code_variants(workspace, {**target, "action": "runs", "cell": fit})
        return dict(enumerate(archive["versions"], start=archive["offset"]))

    def integer(name):
        value = request.get(name, 0)
        if type(value) is not int or value < 0:
            raise ValueError(f"Invalid {name}.")
        return value

    def load(key):
        if not isinstance(key, str) or not (match := re.fullmatch(r"([A-Za-z0-9_-]{1,64}|~)\.(\d{1,8})\.[a-f0-9]{64}", key)):
            raise ValueError("Choose a run_id from list_notebook_runs.")
        fit, number = match[1], int(match[2])
        versions = history(fit)
        if number not in versions or key != _run_id(target, fit, number, versions[number]):
            raise ValueError("Run unavailable or changed. Call list_notebook_runs again.")
        entry = versions[number]
        return entry, {**_run_summary(target, fit, number, entry), "cells": _run_cells(entry)}

    action = request.get("action")
    if action == "list_notebook_runs":
        offset = integer("offset")
        runs = []
        size = 0
        scope = request.get("scope", "all")
        if scope not in ("workflow", "linked", "all"):
            raise ValueError("Choose workflow, linked or all.")
        if scope != "linked":
            runs.extend(_run_summary(target, "~", n, v) for n, v in history("~").items())
        paths = (workspace / target["study"]).glob("runs-*.local.json") if scope != "workflow" else ()
        for path in paths:
            name = re.fullmatch(r"runs-([A-Za-z0-9_-]{1,64})\.local\.json", path.name)
            if not name:
                continue
            size += path.lstat().st_size
            if size > 64_000_000:
                raise ValueError("Study notebook history is too large to list. Review it in Workflow.")
            for number, entry in history(name[1]).items():
                runs.append(_run_summary(target, name[1], number, entry))
        runs.reverse()
        runs.sort(key=lambda r: r["saved"], reverse=True)
        return {"runs": runs[offset:offset+20], "total": len(runs),
                "next_offset": offset+20 if offset+20 < len(runs) else None,
                "order": "archive time, newest first. Linked and workflow displays can overlap."}

    if action == "compare_notebook_runs":
        keys = request.get("run_ids")
        if (not isinstance(keys, list) or not 2 <= len(keys) <= 3
                or not all(isinstance(k, str) for k in keys) or len(set(keys)) != len(keys)):
            raise ValueError("Choose two or three distinct runs.")
        results = []
        sources = []
        for key in keys:
            entry, summary = load(key)
            sources.append({c["id"]: c["source"] for c in entry["cells"]})
            results.append({**summary, "cells": [
                {**meta, "text_preview": "\n".join(o.get("text", "") for o in c["outputs"])[:500]}
                for c, meta in zip(entry["cells"], summary["cells"])
            ]})
        ids = dict.fromkeys(k for source in sources for k in source)
        changed = [key for key in ids if len({s.get(key) for s in sources}) > 1]
        for result, source in zip(results, sources):
            ordered = sorted(result["cells"], key=lambda c: c["cell_id"] not in changed)
            result["cells"] = ordered[:16]
            result["truncated"] = len(ordered) > 16
            for cell in result["cells"][:6]:
                cell["written_calls"] = _written_calls(source[cell["cell_id"]])
        return {"runs": results, "changed_or_missing_source_ids": changed,
                "inputs_verified": False, "limitations": "Saved displays only. Scopes may overlap. "
                "Check inputs and preprocessing. Read full source and outputs with read_notebook_run."}

    if action != "read_notebook_run":
        raise ValueError("Unknown notebook history operation.")
    entry, summary = load(request.get("run_id"))
    index, output, start = integer("cell_index"), integer("output"), integer("text_offset")
    if index >= len(entry["cells"]):
        raise ValueError("Choose a cell_index from this run.")
    cell = entry["cells"][index]
    if output >= max(1, len(cell["outputs"])):
        raise ValueError("Choose an available output.")
    item = cell["outputs"][output] if cell["outputs"] else {}
    text = item.get("text", "")
    png = item.get("png")
    valid = False
    if png and len(png) <= 960000:
        try:
            valid = base64.b64decode(png, validate=True).startswith(b"\x89PNG\r\n\x1a\n")
        except ValueError:
            pass
    summary["output_count"] = len(cell["outputs"])
    summary.pop("cells")
    if "analysis" in cell:
        summary["analysis"] = cell["analysis"]
    summary["written_calls"] = _written_calls(cell["source"])
    return {**summary, "cell_index": index, "source": cell["source"], "output": output,
            "text": text[start:start+4000], "next_text_offset": start+4000 if start+4000 < len(text) else None,
            "png": png if valid else None, "png_omitted": png is not None and not valid}
