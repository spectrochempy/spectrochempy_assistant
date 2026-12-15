"""Explicit native Project snapshots, executed in the study notebook's kernel."""

import ast
import hashlib
import json
import os
import re
import tempfile
import uuid
import weakref
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .study_decisions import project_token
from .study_files import study_documents
from .study_variants import code_variants
from .trial_diagnostics import confirmed_diagnostics


def _follow_statement(statement, execution, paths):
    """Update bindings in statement order, including a model fitted in place."""
    if isinstance(statement, (ast.Import, ast.ImportFrom)):
        for alias in statement.names:
            if alias.name == "*":
                paths.clear()
            paths.pop(alias.asname or alias.name.split(".")[0], None)
        return
    if isinstance(statement, ast.Pass):
        return
    if not isinstance(statement, (ast.Assign, ast.AnnAssign, ast.Expr)):
        # No guesses across dynamic control flow, deletions or mutation.
        paths.clear()
        return
    value = statement.value
    if value is None:
        return
    for node in ast.walk(value):
        if isinstance(node, (ast.NamedExpr, ast.Lambda, ast.comprehension)) or (
            isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id in {"exec", "eval", "globals", "locals"}
        ):
            paths.clear()
            return

    def dependencies_of(expression):
        dependencies = {execution}
        for node in ast.walk(expression):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                dependencies.update(paths.get(node.id, ()))
        return dependencies

    dependencies = dependencies_of(value)
    # fit() often returns self or None. Later model.C and model.St still
    # depend on both model construction and the data supplied to fit.
    if (isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute)
            and value.func.attr in {"fit", "fit_transform"} and isinstance(value.func.value, ast.Name)):
        paths[value.func.value.id] = dependencies
    if isinstance(statement, ast.Expr):
        return
    targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
    # All right-hand expressions see the original bindings, including
    # simultaneous swaps. A single call returning several values shares inputs.
    bindings = {}
    for target in targets:
        unpack = isinstance(target, (ast.List, ast.Tuple))
        parts = target.elts if unpack else [target]
        literal = unpack and isinstance(value, (ast.Tuple, ast.List))
        if literal and (len(value.elts) != len(parts) or any(isinstance(v, ast.Starred) for v in value.elts)):
            paths.clear()
            return
        for i, part in enumerate(parts):
            if not isinstance(part, ast.Name):
                paths.clear()
                return
            bindings[part.id] = dependencies_of(value.elts[i]) if literal else dependencies
    paths.update(bindings)


def _scope(request):
    return (Path(request["workspace"]).resolve() / request["study"], request["study_id"])


def _remember_restore(shell, request, name, data, fingerprint):
    """Remember this binding without keeping a dataset alive or modifying it."""
    history = getattr(getattr(shell, "history_manager", None), "input_hist_raw", None)
    if not history:
        return
    if not hasattr(shell, "_scpy_restores"):
        shell._scpy_restores = {}
    shell._scpy_restores[name] = (
        weakref.ref(data), len(history), _scope(request), request["key"], fingerprint
    )


def _restores(shell, request):
    by_execution = {}
    scope = _scope(request) if request else None
    restores = getattr(shell, "_scpy_restores", {})
    for name, (ref, start, study, key, fingerprint) in list(restores.items()):
        data = ref()
        if data is None or shell.user_ns.get(name) is not data:
            del restores[name]
            continue
        if study != scope:
            continue
        try:
            unchanged = _fingerprint(data) == fingerprint
        except (ValueError, TypeError, AttributeError, IndexError):
            unchanged = False
        if not unchanged:
            del restores[name]
            continue
        by_execution.setdefault(start, {})[name] = {(key, fingerprint)}
    return by_execution


def assignment_evidence(shell, request=None, names=None):
    """Return bounded candidate paths for dataset names, never kernel source."""
    history = getattr(getattr(shell, "history_manager", None), "input_hist_raw", None)
    if not history:
        return {}
    if names is None:
        names = [name for name, value in shell.user_ns.items()
                 if not name.startswith("_") and type(value).__name__ == "NDDataset"]
    if not names:
        return {}
    paths, hashes = {}, {}
    restores = _restores(shell, request)
    start = len(history)
    budget = 1_000_000
    for source in reversed(history[max(1, len(history) - 100):]):
        if not isinstance(source, str) or len(source) > min(100_000, budget):
            break
        budget -= len(source)
        start -= 1
    for execution in range(start, len(history)):
        # Load runs silently between recorded executions. Inject its binding
        # only from that point onward, never into earlier uses of the same name.
        paths.update(restores.get(execution, {}))
        source = history[execution].rstrip("\n")
        try:
            tree = ast.parse(source)
        except (ValueError, SyntaxError, RecursionError):
            paths.clear()
            continue
        hashes[execution] = hashlib.sha256(source.encode()).hexdigest()
        for statement in tree.body:
            _follow_statement(statement, execution, paths)
    cells, origins = {}, {}
    for name in names:
        dependencies = paths.get(name, ())
        steps = sorted(n for n in dependencies if isinstance(n, int))
        if steps:
            cells[name] = [{"execution": n, "sha256": hashes[n]} for n in steps]
            inputs = dict(pair for pair in dependencies if isinstance(pair, tuple))
            if inputs:
                origins[name] = inputs
    return {"paths": cells, "origins": origins}


def _confirmed_paths(proposal, selected, current):
    error = "Cell reference changed. Review the trial again or save without a cell."
    if (not isinstance(proposal, dict) or set(proposal) != set(selected)
            or set(current) != set(selected)):
        raise ValueError(error)
    identifiers = {}
    for name, path in current.items():
        supplied = proposal[name]
        if not isinstance(supplied, list) or len(supplied) != len(path):
            raise ValueError(error)
        for ref, actual in zip(supplied, path):
            if (not isinstance(ref, dict) or not isinstance(ref.get("id"), str)
                    or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", ref["id"])
                    or type(ref.get("execution")) is not int or ref["execution"] != actual["execution"]
                    or ref.get("sha256") != actual["sha256"]
                    or identifiers.setdefault(actual["execution"], ref["id"]) != ref["id"]):
                raise ValueError(error)
            actual["id"] = ref["id"]
    if len(set(identifiers.values())) != len(identifiers):
        raise ValueError(error)
    return current


def _fingerprint(dataset):
    """Check numerical content and axes independently of native archive metadata."""
    import numpy as np

    digest = hashlib.sha256()

    def field(value):
        data = str(value).encode("utf-8")
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)

    def array(value):
        if value is None:
            field(None)
            return
        values = np.asarray(value)
        field(values.shape)
        if values.dtype.kind in "OSU":
            for item in values.flat:
                field("datetime" if isinstance(item, datetime) else "value")
                field(item)
        else:
            field(values.dtype.str)
            digest.update(np.ascontiguousarray(values).tobytes())

    field(dataset.dims)
    field(dataset.units)
    array(dataset.data)
    array(np.broadcast_to(dataset.mask, dataset.shape))
    for dim in dataset.dims:
        coord = dataset.coord(dim)
        if coord is None:
            field(None)
            continue
        if not hasattr(coord, "labels"):
            raise ValueError("This coordinate type cannot be verified yet.")
        field(coord.units)
        field(coord.title)
        array(coord.data)
        array(coord.labels)
    return digest.hexdigest()


def _encode_dates(data, copy):
    """Native dates can lose their zone. Store UTC times and remember offsets."""
    import numpy as np

    dates = {}
    for dim in data.dims:
        coord = data.coord(dim)
        if coord is None or coord.labels is None:
            continue
        labels = copy.coord(dim).labels
        for i, value in enumerate(coord.labels.flat):
            if isinstance(value, datetime) and value.tzinfo is not None:
                if np.shares_memory(coord.labels, labels):
                    raise ValueError("The copy shares coordinate labels with the original.")
                labels.flat[i] = value.astimezone(timezone.utc)
                dates.setdefault(dim, []).append([i, int(value.utcoffset().total_seconds())])
    return dates


def _restore_dates(data, dates):
    for dim, indices in dates.items():
        labels = data.coord(dim).labels
        for i, seconds in indices:
            value = labels.flat[i]
            if value.tzinfo is None:
                value = value.replace(tzinfo=timezone.utc)
            labels.flat[i] = value.astimezone(timezone(timedelta(seconds=seconds)))


def _read_project(scp, folder, index):
    if not isinstance(index, dict) or not isinstance(index.get("datasets"), dict):
        raise ValueError("Invalid study project index.")
    if not re.fullmatch(r"results/project-[0-9a-f]{32}\.pscp", index.get("path", "")):
        raise ValueError("Invalid study project path.")
    path = folder / index["path"]
    if path.is_symlink() or not path.is_file() or path.resolve().parent != folder / "results":
        raise ValueError("The study project is missing or linked. Check the results folder.")
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != index["sha256"]:
        raise ValueError("Project file changed. Check its origin before continuing.")
    project = scp.Project.load(path, content=content)
    groups = index.get("groups", {})
    if sorted(project.projects_names) != sorted(groups):
        raise ValueError("Project groups differ from the study index.")
    keys = list(project.datasets_names)
    for name in project.projects_names:
        group = project[name]
        if group.projects_names or group.meta.label != groups[name]:
            raise ValueError("Project group differs from the study index.")
        keys.extend(f"{name}/{member}" for member in group.datasets_names)
    if sorted(keys) != sorted(index["datasets"]):
        raise ValueError("Project contents differ from the study index.")
    for key, entry in index["datasets"].items():
        checked = project[key]
        if entry.get("dates"):
            checked = checked.copy(deep=True)
            _restore_dates(checked, entry["dates"])
        if _fingerprint(checked) != entry["fingerprint"]:
            raise ValueError(f"Values, mask or axes for {key} did not survive the round trip.")
    return project


def _context(folder, expected, study_id):
    path = folder / "assistant-context.local.json"
    if path.is_symlink():
        raise ValueError("Invalid context file.")
    record = json.loads(path.read_bytes()) if path.exists() else {}
    if record.get("revision", 0) != expected or (record and record.get("study_id") != study_id):
        raise ValueError("Study context changed. Refresh before saving.")
    return next((guide for guide in record.get("guides", []) if guide.get("target")), None)


def _trial(values, index, active):
    """Keep declarations separate from the verified contents of the snapshot."""
    if not isinstance(values, dict):
        raise ValueError("Invalid trial details.")
    inputs = values.get("inputs", [])
    if (not isinstance(inputs, list)
            or any(not isinstance(key, str) or key not in index["datasets"] for key in inputs)
            or len(set(inputs)) != len(inputs)):
        raise ValueError("Choose distinct inputs from the previous project revision.")
    trial = {"inputs": {key: index["datasets"][key]["fingerprint"] for key in inputs}}
    for field in ("parameters", "observation", "diagnostics"):
        value = values.get(field, "")
        if not isinstance(value, str) or len(value) > 2000:
            raise ValueError("Trial text must be at most 2000 characters per field.")
        trial[field] = value
    if active:
        target = active["target"]
        if target.startswith("step-"):
            label = active["steps"][int(target[5:])]["text"]
        else:
            from .guide_service import GUIDE_TARGETS

            label = GUIDE_TARGETS[target]["label"]
        trial["workflow"] = {
            "id": active["id"], "instance": active.get("instance"), "target": target,
            "title": active.get("title", active["id"]), "step": label,
        }
    return trial


def _publish(folder, original, record, project, index, scp, trial, run=None):
    """Only point to a complete, verified revision. Serialize competing publishers."""
    results = folder / "results"
    results.mkdir(exist_ok=True)
    identity = uuid.uuid4().hex
    filename = f"project-{identity}.pscp"
    index["path"] = f"results/{filename}"
    metadata = folder / "study.json"
    lock = folder / ".project-writing"
    with tempfile.TemporaryDirectory(dir=results) as temp:
        path = Path(temp) / filename
        project.dump(path)
        index["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        if run is not None:
            payload = json.dumps(run, ensure_ascii=False).encode()
            trial["run_sha256"] = hashlib.sha256(payload).hexdigest()
            archive = results / f"run-{identity}.json"
            draft = Path(temp) / archive.name
            draft.write_bytes(payload)
            draft.chmod(0o600)
        if trial is not None:
            trial.update(id=identity, path=index["path"], sha256=index["sha256"])
            index.setdefault("trials", []).append(trial)
        pending = Path(temp) / "study.json"
        pending.write_text(json.dumps({**record, "project": index}, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
        pending.chmod(metadata.stat().st_mode & 0o777)
        try:
            lock.mkdir()
        except FileExistsError:
            raise ValueError("Another project save is in progress. Refresh and retry.") from None
        try:
            if metadata.is_symlink() or metadata.read_bytes() != original:
                raise ValueError("Study changed during save. Refresh and retry.")
            destination = results / filename
            if destination.exists() or destination.is_symlink():
                raise ValueError("Project revision already exists.")
            path.rename(destination)
            archived = False
            try:
                if run is not None:
                    if archive.exists() or archive.is_symlink():
                        raise ValueError("Trial archive already exists.")
                    draft.rename(archive)
                    archived = True
                _read_project(scp, folder, index)
                if metadata.is_symlink() or metadata.read_bytes() != original:
                    raise ValueError("Study changed during verification. Refresh and retry.")
                os.replace(pending, metadata)
            except Exception:
                if archived:
                    archive.unlink(missing_ok=True)
                destination.unlink(missing_ok=True)
                raise
        finally:
            lock.rmdir()


def project_action(namespace, request, shell=None):
    """Capture a chosen live variable or reload a verified copy under a fresh name."""
    import spectrochempy as scp

    workspace = Path(request["workspace"]).resolve(strict=True)
    study = request["study"]
    if not re.fullmatch(r"studies/[a-zA-Z0-9][a-zA-Z0-9._-]*", study):
        raise ValueError("Invalid study folder.")
    folder = workspace / study
    if folder.resolve(strict=True) != folder or (folder / "results").resolve() != folder / "results":
        raise ValueError("Project and results must stay in the study.")
    metadata = folder / "study.json"
    if metadata.is_symlink():
        raise ValueError("Invalid study record.")
    original = metadata.read_bytes()
    record = json.loads(original)
    documents = study_documents(folder, record)
    if (not record.get("id") or record["id"] != request["study_id"]
            or study + "/" + documents["notebook"] != request["notebook"]):
        raise ValueError("Study identity changed. Reopen the notebook.")
    index = record.get("project")
    if index is not None and (not isinstance(index, dict) or not index.get("sha256")):
        raise ValueError("Invalid project reference. Check study.json.")
    if (index or {}).get("sha256") != request.get("revision"):
        raise ValueError("Project revision changed. Refresh the study list.")
    project = _read_project(scp, folder, index) if index is not None else scp.Project(name=folder.name)
    if request["action"] == "restore":
        key = request["key"]
        if not index or key not in index["datasets"] or not all(part.isidentifier() for part in key.split("/")):
            raise ValueError("Unknown project dataset.")
        data = project[key].copy(deep=True)
        _restore_dates(data, index["datasets"][key].get("dates", {}))
        if _fingerprint(data) != index["datasets"][key]["fingerprint"]:
            raise ValueError("Restored copy differs from the saved dataset.")
        base = "restored_" + key.replace("/", "_")
        name = base
        i = 1
        while name in namespace:
            i += 1
            name = f"{base}_{i}"
        if metadata.read_bytes() != original:
            raise ValueError("Study changed during restore. Refresh and retry.")
        _remember_restore(shell, request, name, data, index["datasets"][key]["fingerprint"])
        namespace[name] = data
        return {"variable": name}
    if request["action"] != "save":
        raise ValueError("Unknown project action.")
    # Single-variable requests from the original panel keep their flat keys.
    choices = request.get("variables", [request])
    label = request.get("label", "")
    if not isinstance(label, str) or len(label) > 120 or (label and not label.isprintable()):
        raise ValueError("Choose a short, single-line group name.")
    label = label.strip()
    if not isinstance(choices, list) or not choices:
        raise ValueError("Select one or more live datasets.")
    selected = {}
    for choice in choices:
        variable = choice.get("variable") if isinstance(choice, dict) else None
        if not isinstance(variable, str) or not variable.isidentifier() or variable in selected:
            raise ValueError("Choose each dataset variable only once.")
        data = namespace.get(variable)
        if not isinstance(data, scp.NDDataset) or str(id(data)) != choice.get("identity"):
            raise ValueError("Selected variable changed. Choose live datasets again.")
        selected[variable] = data
    active = _context(folder, request["context_revision"], record["id"])
    focus = {k: active[k] for k in ("id", "instance", "target") if k in active} if active else None
    if index is None:
        index = {"datasets": {}}
    trial = _trial(request["trial"], index, active) if "trial" in request else None
    if trial is not None and "diagnostic_tokens" in request["trial"]:
        trial["result_diagnostics"] = confirmed_diagnostics(namespace, selected, request["trial"]["diagnostic_tokens"])
    if trial is not None and "cell_paths" in request["trial"]:
        evidence = assignment_evidence(shell, request, selected)
        trial["cell_paths"] = _confirmed_paths(
            request["trial"]["cell_paths"], selected, evidence.get("paths", {})
        )
        proposed = request["trial"].get("restored_inputs", {})
        confirmed = {}
        for variable, origins in evidence.get("origins", {}).items():
            for key, fingerprint in origins.items():
                if key not in trial["inputs"] or trial["inputs"][key] != fingerprint:
                    continue
                confirmed.setdefault(variable, {})[key] = fingerprint
        if proposed != confirmed:
            raise ValueError("Restored input changed. Review the trial and its inputs again.")
        if confirmed:
            trial["restored_inputs"] = confirmed
            parents = {}
            for previous in index.get("trials", []):
                for key, fingerprint in previous["outputs"].items():
                    if any(inputs.get(key) == fingerprint for inputs in confirmed.values()):
                        if key in parents:
                            raise ValueError("Ambiguous parent trial. Check study.json.")
                        parents[key] = previous["id"]
            if parents:
                trial["parent_trials"] = parents
    name = None
    container = project
    if label or len(selected) > 1:
        groups = index.setdefault("groups", {})
        name = f"run_{len(groups) + 1:03d}"
        groups[name] = label or name
        container = scp.Project(name=name, label=groups[name])
        project.add_project(container)
    saved = datetime.now(timezone.utc).isoformat(timespec="seconds")
    keys = []
    for variable, data in selected.items():
        member = variable if name else f"v{len(index['datasets']) + 1:03d}_{variable}"
        key = f"{name}/{member}" if name else member
        copy = data.copy(deep=True)
        dates = _encode_dates(data, copy)
        container.add_dataset(copy, name=member)
        index["datasets"][key] = {
            "variable": variable, "shape": list(data.shape), "units": str(data.units or ""),
            "saved": saved, "focus": focus, "context_revision": request["context_revision"],
            "dates": dates, "fingerprint": _fingerprint(data), "spectrochempy": scp.__version__,
        }
        keys.append(key)
    if trial is not None:
        by_variable = dict(zip(selected, keys, strict=True))
        for match in trial.get("result_diagnostics", []):
            match["output"] = by_variable[match["variable"]]
            if match["fingerprint"] != index["datasets"][match["output"]]["fingerprint"]:
                raise ValueError("Output changed while recording diagnostics. Review the trial again.")
        trial.update(
            label=label or name or keys[0], saved=saved, notebook=documents["notebook"],
            context_revision=request["context_revision"], spectrochempy=scp.__version__,
            outputs={key: index["datasets"][key]["fingerprint"] for key in keys},
        )
    run = None
    if trial is not None and "run" in request["trial"]:
        choice = request["trial"]["run"]
        history = code_variants(workspace, {**request, "action": "runs", "cell": "~"})
        if (not isinstance(choice, dict) or choice.get("revision") != history["revision"]
                or type(choice.get("index")) is not int or not 0 <= choice["index"] < len(history["versions"])):
            raise ValueError("Run history changed. Review the selected run again.")
        run = history["versions"][choice["index"]]
    _publish(folder, original, record, project, index, scp, trial, run)
    return {"project": index, "project_token": project_token(index), "key": keys[0], "keys": keys}
