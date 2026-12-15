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


def _qualified(node):
    """Only direct attribute chains, without evaluating objects or indexing."""
    attrs = []
    while isinstance(node, ast.Attribute) and len(attrs) < 10:
        attrs.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        return ".".join([node.id, *reversed(attrs)])


def _arguments(call):
    # Avoid exposing paths, string literals or arbitrary source in the panel.
    args = []
    for arg in call.args[:6]:
        name = _qualified(arg)
        if name:
            args.append(name[:48])
        elif isinstance(arg, ast.Constant) and type(arg.value) in (float, int, bool):
            args.append(str(arg.value)[:32])
        elif (isinstance(arg, ast.UnaryOp) and isinstance(arg.op, ast.USub)
              and isinstance(arg.operand, ast.Constant) and type(arg.operand.value) in (int, float)):
            args.append("-" + str(arg.operand.value)[:32])
        else:
            args.append("…")
    if len(call.args) > 6:
        args.append("…")
    for kw in call.keywords[:6]:
        if (name := _qualified(kw.value)) and (kw.arg or isinstance(kw.value, ast.Name)):
            args.append((kw.arg[:32] + "=" if kw.arg else "**") + name[:48])
    if options := _settings(call):
        args.append(options)
    return ", ".join(args)[:180]


def _references(value, sources, modules, functions):
    """Collect call sites in source order. Never expand deferred bodies."""
    nodes, names, calls = [(value, False, frozenset())], set(), []
    nmr = False
    while nodes:
        node, repeated, hidden = nodes.pop()
        if isinstance(node, ast.Lambda):
            continue
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            # The first iterable is evaluated outside the comprehension scope.
            nodes.append((node.generators[0].iter, repeated, hidden))
            hidden = hidden.union(n.id for gen in node.generators for n in ast.walk(gen.target)
                                  if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store))
            for i, gen in enumerate(node.generators):
                if i:
                    nodes.append((gen.iter, True, hidden))
                nodes.extend((condition, True, hidden) for condition in gen.ifs)
            values = [node.key, node.value] if isinstance(node, ast.DictComp) else [node.elt]
            nodes.extend((child, True, hidden) for child in values)
            continue
        nodes.extend((child, repeated, hidden) for child in ast.iter_child_nodes(node))
        if isinstance(node, ast.Name) and node.id in hidden:
            continue
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            names.add(node.id)
            nmr |= modules.get(node.id, "").startswith("spectrochempy.nmr")
        if isinstance(node, ast.Attribute) and node.attr == "nmr" and isinstance(node.value, ast.Name) and node.value.id not in hidden:
            nmr |= modules.get(node.value.id) == "spectrochempy"
        if not isinstance(node, ast.Call):
            continue
        if isinstance(node.func, ast.Name) and node.func.id in functions and node.func.id not in hidden:
            calls.append((node, node.func.id, functions[node.func.id], repeated))
            continue
        if not isinstance(node.func, ast.Attribute):
            continue
        root = node.func.value
        while isinstance(root, (ast.Call, ast.Attribute, ast.Subscript)):
            root = root.func if isinstance(root, ast.Call) else root.value
        if isinstance(root, ast.Name) and root.id not in hidden and (root.id in modules or root.id in sources):
            method = node.func.attr
            if not method.startswith("_"):
                calls.append((node, method, None, repeated))
    calls.sort(key=lambda item: (item[0].end_lineno, item[0].end_col_offset))
    return {sources[n] for n in names if n in sources}, calls, nmr


def analyze(cells):
    if not isinstance(cells, list) or len(cells) > 1000 or any(
        not isinstance(s, str) or len(s) > 64000 for s in cells
    ) or sum(map(len, cells)) > 500000:
        raise ValueError("Invalid notebook")
    models, origins, latest, fits = {}, {}, {}, []

    # Edges describe source-level references, never kernel state or observed provenance.
    sources, operations = {}, {}
    modules = {"scp": "spectrochempy"}

    functions = {}
    remaining = 2000

    def trace(value, targets, fit=None, *, mutation=None):
        if value is None:
            return []
        nonlocal remaining
        parents, sites, nmr = _references(value, sources, modules, functions)
        calls = [method[:64] for _, method, _, _ in sites]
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
        for node, method, definition, repeated in sites:
            details = item.setdefault("details", [])
            if len(details) >= 80 or not remaining:
                item["truncated"] = True
                break
            detail = dict(name=(_qualified(node.func) or method)[:96],
                          start=node.lineno, end=node.end_lineno, arguments=_arguments(node))
            if targets and (node is value or getattr(value, "elt", None) is node):
                detail["output"] = targets[0][:64]
            if definition:
                detail["definition"] = definition
            if repeated:
                detail["repeated"] = True
            details.append(detail)
            remaining -= 1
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
        functions.pop(name, None)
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
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                forget(stmt.name)
                functions[stmt.name] = dict(index=index, start=stmt.lineno, end=stmt.end_lineno)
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
            alias = _qualified(value) if name else None
            if alias:
                root, _, suffix = alias.partition(".")
                alias = modules.get(root)
                if alias and suffix:
                    alias = (alias + "." + suffix)[:256]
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
            if alias:
                modules[name] = alias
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
            functions.clear()
            # A display magic does not change module aliases or undo shadowing.
            # A namespace reset does invalidate known imports.
            if re.search(r"(?m)^\s*%reset(?:\s|$)", source):
                modules.clear()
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


def _section(stmt):
    """Suggest editable headings using syntax, without importing a plugin."""
    if isinstance(stmt, (ast.Import, ast.ImportFrom)):
        return "imports", "Import modules"
    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return "definition", "Define " + stmt.name[:64]
    if isinstance(stmt, (ast.For, ast.While, ast.AsyncFor)):
        if any(isinstance(n, ast.Call) and (_qualified(n.func) or "").endswith(".normal")
               for n in ast.walk(stmt)):
            return "loop", "Sample Gaussian noise"
        return "loop", "Process " + (_qualified(getattr(stmt, "iter", None)) or "the series")
    value = getattr(stmt, "value", None)
    target = stmt.targets[0] if isinstance(stmt, ast.Assign) else getattr(stmt, "target", None)
    output = _qualified(target)
    call = _qualified(value.func) if isinstance(value, ast.Call) else None
    method = (call or "").split(".")[-1]
    if (_qualified(value) or "").startswith("scp."):
        return "alias", "Define module aliases"
    if method in ("fit", "fit_transform"):
        return "fit", "Fit " + (output or call.rsplit(".", 1)[0])[:64]
    if method.startswith("plot") or method == "multiplot":
        return "plot", "Plot " + (call.rsplit(".", 1)[0][:64] if "." in call and not call.startswith("scp.") else "results")
    if method.startswith("read"):
        return "read", "Read " + (output or "data")[:64]
    if method.endswith("_response"):
        return "response", "Compute " + method[:-9].upper()[:48] + " response"
    if method == "build_kernel":
        return "kernel", "Build " + (output or "kernel")[:64]
    if method in ("linspace", "arange", "Coord"):
        return "coordinates", "Define coordinates"
    if method in ("zeros", "ones", "empty", "NDDataset"):
        return "dataset", "Prepare " + (output or "datasets")[:64]
    if isinstance(value, ast.Dict) or method == "dict":
        return "settings", "Define " + (output or "parameters")[:64]
    return "other", "Prepare " + output[:64] if output else "Continue analysis"


def organize_cell(source):
    """Return possible first lines, never rewritten Python or executed results."""
    if not isinstance(source, str) or len(source) > 64000:
        raise ValueError("Invalid cell")
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        lines = source.split("\n")
        line = min(max(error.lineno or 1, 1), len(lines))
        if lines[line - 1].lstrip().startswith(("%", "!", "?")):
            return {"line": line, "reason": "IPython commands cannot be split. Keep this command in a separate cell."}
        return {"line": line, "reason": f"Python reported {error.msg[:160]}. Check this line and the preceding code."}
    except (RecursionError, OverflowError, ValueError):
        return {"reason": "Python could not parse this cell. Check for invalid characters or deeply nested expressions."}
    if len(tree.body) > 200:
        return {"reason": "Choose a cell with at most 200 top-level statements."}
    lines = source.split("\n")
    sections = []
    previous_end, previous_kind = 0, None
    for stmt in tree.body:
        if isinstance(stmt, ast.ImportFrom) and stmt.module == "__future__":
            return {"reason": "Keep future imports and their dependent code together."}
        start = min([stmt.lineno, *(d.lineno for d in getattr(stmt, "decorator_list", []))])
        if start <= previous_end:
            # Statements on the same physical line stay together.
            previous_end = stmt.end_lineno
            continue
        kind, title = _section(stmt)
        # Keep leading comments with the statement they describe.
        gap = lines[previous_end:start - 1]
        while start > previous_end + 1 and lines[start - 2].lstrip().startswith("#"):
            start -= 1
        separate = (not sections or any(not line.strip() for line in gap)
                    or kind in ("fit", "read", "response", "definition", "loop")
                    or kind in ("coordinates", "settings", "dataset", "plot") and kind != previous_kind
                    or previous_kind in ("definition", "loop", "imports") and kind != previous_kind)
        if kind == "alias" and previous_kind == "imports":
            separate = False
        if kind == "dataset" and kind == previous_kind and not separate:
            sections[-1]["title"] = "Prepare datasets"
        sections.append(dict(start=start if sections else 1, title=title, split=separate))
        previous_end, previous_kind = stmt.end_lineno, kind
    if len(sections) < 2:
        return {"reason": "This cell has no separate top-level statements to split."}
    for i, section in enumerate(sections):
        stop = sections[i + 1]["start"] - 1 if i + 1 < len(sections) else len(lines)
        try:
            ast.parse("\n".join(lines[section["start"] - 1:stop]))
        except (SyntaxError, RecursionError, OverflowError, ValueError):
            return {"reason": "Could not separate the statements safely."}
    if not any(item["split"] for item in sections[1:]):
        sections[1]["split"] = True
    return {"sections": sections}


def organize_notebook(sources):
    """Plan each submitted Python cell separately, keeping their original order."""
    if (not isinstance(sources, list) or len(sources) > 1000
            or any(not isinstance(s, str) for s in sources) or sum(map(len, sources)) > 500000):
        raise ValueError("Invalid notebook")
    return {"plans": [
        organize_cell(source) if len(source) <= 64000 else {"reason": "Cell too large to organize."}
        for source in sources
    ]}
