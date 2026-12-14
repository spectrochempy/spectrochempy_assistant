"""Static, best-effort operation and fit suggestions in notebook order. Never evaluate source."""
import ast
import re


def _constructor(node):
    if not isinstance(node, ast.Call):
        return None
    parts = []
    func = node.func
    while isinstance(func, ast.Attribute):
        parts.append(func.attr)
        func = func.value
    if parts and parts[0][0].isupper() and isinstance(func, ast.Name) and func.id == "scp":
        return ".".join(reversed(parts))


def _names(node):
    if isinstance(node, ast.Name):
        yield node.id
    elif isinstance(node, ast.Subscript):
        yield from _names(node.value)
    elif isinstance(node, (ast.List, ast.Tuple)):
        for item in node.elts:
            yield from _names(item)


def _settings(call):
    """Report only short numeric and boolean literals, never paths or expressions."""
    options = []
    for kw in call.keywords:
        value = kw.value
        sign = ""
        if isinstance(value, ast.UnaryOp) and isinstance(value.op, (ast.UAdd, ast.USub)):
            sign = "-" if isinstance(value.op, ast.USub) else "+"
            value = value.operand
        if (kw.arg and isinstance(value, ast.Constant)
                and type(value.value) in (int, float, bool, type(None))
                and len(kw.arg) <= 48 and len(str(value.value)) <= 32):
            options.append(f"{kw.arg}={sign}{value.value}")
    return ", ".join(options)[:160]


def _references(value, sources, modules):
    """Report public calls in expression order, skipping deferred function bodies."""
    nodes, names, calls = [value], set(), []
    nmr = False
    while nodes:
        node = nodes.pop()
        if isinstance(node, ast.Lambda):
            continue
        nodes.extend(ast.iter_child_nodes(node))
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            names.add(node.id)
            nmr |= modules.get(node.id, "").startswith("spectrochempy.nmr")
        if isinstance(node, ast.Attribute) and node.attr == "nmr" and isinstance(node.value, ast.Name):
            nmr |= modules.get(node.value.id) == "spectrochempy"
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        root = node.func.value
        while isinstance(root, (ast.Call, ast.Attribute, ast.Subscript)):
            root = root.func if isinstance(root, ast.Call) else root.value
        if isinstance(root, ast.Name) and (root.id in modules or root.id in sources):
            method = node.func.attr
            if not method.startswith("_"):
                calls.append((node.end_lineno, node.end_col_offset, method[:64]))
    return {sources[n] for n in names if n in sources}, [c[2] for c in sorted(calls)], nmr


def analyze(cells):
    if not isinstance(cells, list) or len(cells) > 1000 or any(
        not isinstance(s, str) or len(s) > 64000 for s in cells
    ) or sum(map(len, cells)) > 500000:
        raise ValueError("Invalid notebook")
    models, origins, latest, fits = {}, {}, {}, []

    # Edges describe source-level references, never kernel state or observed provenance.
    sources, operations = {}, {}
    modules = {"scp": "spectrochempy"}

    def trace(value, targets, fit=None, *, mutation=None):
        if value is None:
            return []
        parents, calls, nmr = _references(value, sources, modules)
        if mutation in sources:
            parents.add(sources[mutation])
            if isinstance(value, ast.Attribute) and value.attr == "MASKED":
                calls.append("mask")
        if not (calls or parents or fit):
            return []
        targets = [n for n in targets if n != "_"]
        item = operations.setdefault(index, dict(index=index, parents=set(), calls=[], plots=0, nmr=False))
        item["parents"].update(parents - {index})
        item["nmr"] |= nmr
        for method in calls:
            if method.startswith("plot") or method == "multiplot":
                item["plots"] += 1
            if method not in item["calls"] and len(item["calls"]) < 8:
                item["calls"].append(method)
        if targets and any(c == "read" or c.startswith("read_") for c in calls):
            item["reader"] = targets[0][:64]
        if targets and (calls or "output" not in item):
            item["output"] = targets[0][:64]
        return targets

    def forget(name):
        modules.pop(name, None)
        sources.pop(name, None)
        models.pop(name, None)
        latest.pop(name, None)
        origins.pop(name, None)
        for previous in current:
            if previous["variable"] == name:
                previous["variable"] = None

    def visit(statements):
        for stmt in statements:
            if isinstance(stmt, (ast.Import, ast.ImportFrom)):
                prefix = (stmt.module or "") + "." if isinstance(stmt, ast.ImportFrom) else ""
                for alias in stmt.names:
                    key = alias.asname or alias.name.split(".")[0]
                    forget(key)
                    module = prefix + alias.name
                    if module.split(".")[0] == "spectrochempy":
                        modules[key] = module
                continue
            if isinstance(stmt, ast.With):
                for item in stmt.items:
                    for name in _names(item.optional_vars):
                        forget(name)
                visit(stmt.body)
                continue
            if isinstance(stmt, ast.AugAssign) and isinstance(stmt.target, ast.Name):
                tracked = trace(stmt.value, [stmt.target.id], mutation=stmt.target.id)
                forget(stmt.target.id)
                if tracked:
                    sources[stmt.target.id] = index
                origins[stmt.target.id] = index
                continue
            if not isinstance(stmt, (ast.Assign, ast.AnnAssign, ast.Expr)):
                for node in ast.walk(stmt):
                    if isinstance(node, ast.alias):
                        forget(node.asname or node.name.split(".")[0])
                    elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        forget(node.name)
                    elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                        forget(node.id)
                continue
            targets = stmt.targets if isinstance(stmt, ast.Assign) else [getattr(stmt, "target", None)]
            name = targets[0].id if len(targets) == 1 and isinstance(targets[0], ast.Name) else None
            value = stmt.value
            for node in ast.walk(stmt):
                if isinstance(node, ast.NamedExpr):
                    forget(node.target.id)
            result = isinstance(value, ast.Attribute) and value.attr == "result"
            call = value.value if result else value
            fit = None
            if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute):
                receiver = call.func.value
                owner = receiver.id if isinstance(receiver, ast.Name) else None
                model = models.get(owner) or (_constructor(receiver) if "scp" in modules else None, index, receiver)
                if call.func.attr in ("fit", "fit_transform") and model[0]:
                    args = [*call.args, *(k.value for k in call.keywords)]
                    inputs = {n: origins.get(n) for arg in args for n in _names(arg)}
                    variable = owner or (name if call.func.attr == "fit" else None)
                    fit = dict(simple=bool(call.args and isinstance(call.args[0], ast.Name)),
                               method=model[0][:80], constructor=model[1], index=index,
                               inputs=list(inputs.items())[:12], inspect=[], variable=variable,
                               result_only=bool(result and not owner))
                    constructor = model[2]
                    options = _settings(constructor)
                    if options:
                        fit["options"] = options
                    if model[0] == "Pipeline":
                        fit["stages"] = [method[:64] for n in ast.walk(constructor)
                                         if n is not constructor and (method := _constructor(n))][:12]
                elif owner in latest and call.func.attr.startswith(("plot", "transform", "predict")):
                    latest[owner]["inspect"].append(index)
            elif result and isinstance(call, ast.Name) and call.id in latest:
                latest[call.id]["inspect"].append(index)
            mutation = None
            if len(targets) == 1 and isinstance(targets[0], ast.Subscript):
                mutation = next(_names(targets[0]), None)
                if mutation not in sources:
                    mutation = None
            tracked = trace(value, [mutation] if mutation else [
                n for t in targets if not isinstance(t, ast.Subscript) for n in _names(t)
            ], fit, mutation=mutation)
            for target in targets:
                if not isinstance(target, ast.Subscript):
                    for key in _names(target):
                        forget(key)
                        origins[key] = index
            for key in tracked:
                sources[key] = index
            if name and "scp" in modules and (method := _constructor(value)):
                models[name] = (method, index, value)
            if fit:
                if fit["variable"] == "_" or (owner and owner == name and (result or call.func.attr != "fit")):
                    fit["variable"] = None
                if fit["variable"]:
                    sources[fit["variable"]] = index
                    for previous in current:
                        if previous["variable"] == fit["variable"]:
                            previous["variable"] = None
                    latest[fit["variable"]] = fit
                current.append(fit)
                fits.append(fit)
                if len(fits) > 128:
                    raise ValueError("Too many fits")

    for index, source in enumerate(cells):
        current = []
        if not source.strip():
            continue
        try:
            tree = ast.parse(source)
            visit(tree.body)
        except (SyntaxError, RecursionError, OverflowError):
            sources.clear()
            models.clear()
            latest.clear()
            origins.clear()
        for item in current:
            if not re.fullmatch(r"[A-Za-z_]\w{0,79}", item["variable"] or "", re.ASCII):
                item["variable"] = None
    for item in operations.values():
        item["parents"] = sorted(item["parents"])[:64]
    return {"fits": fits, "operations": list(operations.values())}


def _compact(value, output=False):
    import math

    if not output:
        if type(value) in (bool, int, float) and math.isfinite(value):
            return str(value)
        if isinstance(value, str) and re.fullmatch(r"[\w .+-]{1,60}", value):
            return value
    shape = getattr(value, "shape", None)
    if isinstance(shape, tuple) and len(shape) <= 8:
        units = str(getattr(value, "units", "") or "")[:30]
        if not output and getattr(value, "size", 0) in range(1, 13):
            data = getattr(value, "masked_data", value)
            if getattr(value, "is_masked", False):
                return "masked · shape " + str(shape) + " " + units
            if hasattr(data, "tolist"):
                items = data.tolist()
                if not isinstance(items, list):
                    items = [items]
                if all(type(v) in (int, float, bool) and math.isfinite(v) for v in items):
                    return ", ".join(map(str, items)) + " " + units
        return "shape " + str(shape) + " " + units


def summary(model, result_only):
    if not re.match(r"^spectrochempy(?:_\w+)?(?:\.|$)", type(model).__module__):
        return ""
    result = model if result_only else getattr(model, "result", None)
    title = getattr(result, "estimator", None) or type(model).__name__
    lines = [str(title)[:80]]
    groups = []
    if not result_only and hasattr(model, "get_params"):
        try:
            groups.append(("Model", model.get_params()))
        except Exception:
            pass
    for key in ("parameters", "diagnostics", "outputs"):
        groups.append((key.capitalize(), getattr(result, key, None)))
    for label, values in groups:
        if not isinstance(values, dict):
            continue
        section = []
        for name, value in values.items():
            if len(section) == 20:
                break
            if (not isinstance(name, str) or not re.fullmatch(r"\w{1,60}", name)
                    or re.search(r"token|password|secret|path|key|file|script|credential", name, re.I)):
                continue
            try:
                text = _compact(value, label == "Outputs")
            except Exception:
                continue
            if text is not None:
                section.append(f"  {name} = {text.strip()}")
        if section:
            lines.extend([label, *section])
    return "\n".join(lines)[:4000] if len(lines) > 1 else ""


def capture(namespace, names):
    """Called only by confirmed notebook runs, inside the executing kernel."""
    from IPython.display import JSON

    records = []
    for name, result_only in names[:8]:
        try:
            text = summary(namespace.get(name), bool(result_only))
            if text:
                records.append(name + " · " + text)
        except Exception:
            continue
    return JSON({"summary": "\n\n".join(records)[:8000]})
