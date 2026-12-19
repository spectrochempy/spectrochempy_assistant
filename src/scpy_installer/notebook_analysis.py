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
        if (isinstance(arg, ast.Call) and isinstance(arg.func, ast.Attribute)
                and arg.func.attr == "copy" and not arg.args and not arg.keywords
                and (original := _qualified(arg.func.value))):
            args.append(original[:48] + ".copy()")
            continue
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
            if isinstance(node.func, ast.Name) and node.func.id not in hidden:
                api = _api_name(node, modules)
                if api in ("spectrochempy.read_csv", "spectrochempy.ActionMassKinetics"):
                    calls.append((node, api.rsplit(".", 1)[-1], None, repeated))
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


def _numeric(node):
    if isinstance(node, ast.Constant) and type(node.value) in (float, int):
        text = str(node.value)
        if len(text) <= 24 and text != "inf":
            return text


def _kinetics(args, literals):
    """Recognize simple reaction schemes and adjacent numeric starting values."""
    def resolve(node):
        return literals.get(node.id) if isinstance(node, ast.Name) else node

    if len(args) != 3:
        return
    scheme, initial, rates = args
    if isinstance(rates, ast.Call) and _qualified(rates.func) == "list" and len(rates.args) == 1:
        rates = rates.args[0]
    scheme, initial, rates = map(resolve, (scheme, initial, rates))
    sequence = (ast.List, ast.Tuple)
    if not (isinstance(scheme, sequence) and isinstance(initial, ast.Dict)
            and isinstance(rates, sequence) and 0 < len(scheme.elts) == len(rates.elts) <= 6
            and 0 < len(initial.keys) <= 8):
        return
    reactions = []
    species = set()
    symbol = r"[A-Za-z]\w{0,11}"
    for node in scheme.elts:
        text = getattr(node, "value", None)
        if not isinstance(text, str) or not re.fullmatch(fr"{symbol} *-> *{symbol}", text):
            return
        left, right = map(str.strip, text.split("->"))
        species.update([left, right])
        reactions.append(f"{left} → {right}")
    keys = [getattr(k, "value", None) for k in initial.keys]
    values = [_numeric(v) for v in initial.values]
    constants = [_numeric(v) for v in rates.elts]
    if all(isinstance(k, str) and k in species for k in keys) and all(values + constants):
        return {"reactions": reactions, "initial": [f"{k}={v}" for k, v in zip(keys, values)],
                "rates": constants}


def _context(call, method, literals):
    if method == "ActionMassKinetics":
        if kinetics := _kinetics(call.args, literals):
            return {"kinetics": kinetics}
    if method == "ModelProfile":
        for kw in call.keywords:
            if kw.arg == "components" and isinstance(kw.value, (ast.List, ast.Tuple)):
                indices = [_numeric(v) for v in kw.value.elts]
                if 0 < len(indices) <= 12 and all(indices):
                    return {"components": indices}
    if method == "MCRALS":
        for kw in call.keywords:
            if kw.arg == "constraints" and isinstance(kw.value, (ast.List, ast.Tuple)):
                names = [_qualified(v) for v in kw.value.elts]
                if 0 < len(names) <= 8 and all(n and len(n) <= 48 for n in names):
                    return {"constraints": names}
    return {}


def _assignment_lines(statements):
    """Bound the hints used to locate a failed top-level assignment."""
    rows = []
    for stmt in statements:
        if isinstance(stmt, ast.Assign):
            targets = stmt.targets
        elif isinstance(stmt, ast.AnnAssign) and stmt.value is not None:
            targets = [stmt.target]
        else:
            continue
        names = [node.id for target in targets for node in ast.walk(target)
                 if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
                 and node.id != "_" and len(node.id) <= 64]
        if names:
            rows.append([stmt.lineno, stmt.end_lineno, names[:6]])
            if len(rows) == 64:
                break
    return rows


def _phase_input(call, modules):
    """Literal phase angles and UTF-8 token locations for a single call."""
    if not isinstance(call.func, ast.Attribute) or not isinstance(call.func.value, ast.Name):
        return
    name = call.func.value.id
    functional = modules.get(name) == "spectrochempy"
    if functional:
        if len(call.args) != 1 or not isinstance(call.args[0], ast.Name):
            return
        name = call.args[0].id
    elif call.args:
        return
    if not re.fullmatch(r"[a-zA-Z_]\w{0,62}", name, re.ASCII):
        return
    values, spans = {}, {}
    for kw in call.keywords:
        if kw.arg not in ("phc0", "phc1", "pivot") or kw.arg in values:
            return
        node = kw.value
        sign = 1
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            sign = -1 if isinstance(node.op, ast.USub) else 1
            node = node.operand
        if _numeric(node) is None or kw.value.lineno != kw.value.end_lineno:
            return
        value = sign * node.value
        if kw.arg == "pivot":
            if not 0 <= value < 262144 or int(value) != value:
                return
            value = int(value)
        elif abs(value) > 100000:
            return
        values[kw.arg] = value
        spans[kw.arg] = [kw.value.lineno, kw.value.col_offset, kw.value.end_col_offset]
    # Insert missing options before the first keyword, leaving comments intact.
    first = call.keywords[0] if call.keywords else None
    insert = [first.lineno, first.col_offset] if first else [call.end_lineno, call.end_col_offset - 1]
    return dict(source=name, values=values, spans=spans, insert=insert, functional=functional,
                start=[call.lineno, call.col_offset], end=[call.end_lineno, call.end_col_offset])


def _plot_hints(call, modules, detail, phases):
    """Only direct dataset references, never evaluate a plot argument."""
    receiver = call.func.value
    kw = {arg.arg: arg.value for arg in call.keywords}
    zoom = "xlim" not in kw and None not in kw
    if call.func.attr == "plot":
        target = receiver
    elif (isinstance(receiver, ast.Name) and modules.get(receiver.id) == "spectrochempy"
          and not any(isinstance(arg, ast.Starred) for arg in call.args)):
        curves = call.args[0] if call.args else kw.get("datasets")
        if not isinstance(curves, (ast.List, ast.Tuple)) or not curves.elts:
            return
        target = curves.elts[0]
        method = call.args[1] if len(call.args) > 1 else kw.get("method", ast.Constant("scatter"))
        if (isinstance(method, ast.Constant) and method.value in ("pen", "scatter")
                and not (kw.keys() & {None, "imag", "show_complex"})
                and any(isinstance(curve, ast.Attribute) and curve.attr == "real"
                        and isinstance(curve.value, ast.Name) for curve in curves.elts)):
            detail["plot_real_projection"] = True
        if duplicate := _duplicate_curve(call, curves, kw):
            detail["duplicate_curve"] = duplicate
        elif phases and (hint := _phase_label(call, curves, kw, phases)):
            detail["phase_label"] = hint
    else:
        return
    if zoom and (ref := _qualified(target)) and re.fullmatch(r"[a-zA-Z_]\w{0,62}(?:\.real)?", ref):
        detail["zoom_reference"] = ref


def _phase_label(call, curves, keywords, phases):
    """Compare only literal degree labels with simple zero-order corrections."""
    labels = call.args[3] if len(call.args) > 3 else keywords.get("labels")
    if not (isinstance(labels, (ast.List, ast.Tuple)) and 1 <= len(labels.elts) <= 128
            and len(labels.elts) == len(curves.elts)):
        return
    for curve, label in zip(curves.elts, labels.elts):
        ref = _qualified(curve)
        if not (ref and isinstance(label, ast.Constant) and isinstance(label.value, str)):
            continue
        name = ref.removesuffix(".real")
        if name not in phases or len(name) > 64 or len(label.value) > 32:
            continue
        angle = re.fullmatch(r"([+-]?\d+(?:\.\d+)?)\s*°", label.value.strip())
        if angle and abs((float(angle[1]) - phases[name] + 180) % 360 - 180) > 1e-6:
            return dict(variable=name, angle=phases[name], label=float(angle[1]))


def _duplicate_curve(call, curves, keywords):
    """Report one repeated reference per plot, without returning label text."""
    labels = call.args[3] if len(call.args) > 3 else keywords.get("labels")
    if not (isinstance(curves, (ast.List, ast.Tuple)) and isinstance(labels, (ast.List, ast.Tuple))
            and len(curves.elts) == len(labels.elts) and 2 <= len(curves.elts) <= 128):
        return
    if any(isinstance(arg, ast.Starred) for arg in curves.elts + labels.elts):
        return
    seen = {}
    for i, (curve, label) in enumerate(zip(curves.elts, labels.elts)):
        ref = _qualified(curve)
        if not (ref and len(ref) <= 96 and isinstance(label, ast.Constant)
                and isinstance(label.value, str) and label.value.strip()):
            continue
        first = seen.setdefault(ref, i)
        other = labels.elts[first]
        if other.value.strip() != label.value.strip():
            return dict(reference=ref, positions=[first + 1, i + 1],
                        spans=[[n.lineno, n.col_offset, n.end_col_offset] if n.lineno == n.end_lineno else None
                               for n in (other, label)])


def _fft_input(statements):
    """Recognize simple displayed FFTs with a leading slice or explicit grid size."""
    if len(statements) < 2:
        return None
    *prefix, assign, display = statements
    if not (isinstance(assign, ast.Assign) and len(assign.targets) == 1
            and isinstance(assign.targets[0], ast.Name) and isinstance(display, ast.Expr)
            and isinstance(display.value, ast.Name) and display.value.id == assign.targets[0].id):
        return None
    call = assign.value
    if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
            and call.func.attr == "fft" and not call.args):
        return None
    source = call.func.value
    info = {"output": display.value.id}
    if call.keywords:
        if len(call.keywords) != 1 or call.keywords[0].arg not in ("size", "si"):
            return None
        size = call.keywords[0].value
        if isinstance(size, ast.Name) and prefix:
            binding = prefix.pop()
            if not (isinstance(binding, ast.Assign) and len(binding.targets) == 1
                    and isinstance(binding.targets[0], ast.Name) and binding.targets[0].id == size.id):
                return None
            size = binding.value
        factors = [size.left, size.right] if isinstance(size, ast.BinOp) and isinstance(size.op, ast.Mult) else [size]
        if not all(isinstance(n, ast.Constant) and type(n.value) is int and 0 < n.value < 2**31 for n in factors):
            return None
        info["requested"] = factors[0].value * (factors[1].value if len(factors) == 2 else 1)
        if info["requested"] >= 2**31:
            return None
    if (isinstance(source, ast.Call) and isinstance(source.func, ast.Attribute)
            and source.func.attr == "copy" and not source.args and not source.keywords):
        source = source.func.value
    if isinstance(source, ast.Name) and prefix:
        alias = prefix.pop()
        if not (isinstance(alias, ast.Assign) and len(alias.targets) == 1
                and isinstance(alias.targets[0], ast.Name) and alias.targets[0].id == source.id):
            return None
        source = alias.value
    if isinstance(source, ast.Subscript) and isinstance(source.slice, ast.Slice):
        part = source.slice
        if part.lower or part.step:
            return None
        upper = part.upper
        if isinstance(upper, ast.Name) and prefix:
            size = prefix.pop()
            if not (isinstance(size, ast.Assign) and len(size.targets) == 1
                    and isinstance(size.targets[0], ast.Name) and size.targets[0].id == upper.id):
                return None
            upper = size.value
        if not (isinstance(upper, ast.Constant) and type(upper.value) is int and 0 < upper.value < 2**31):
            return None
        info["limit"] = upper.value
        source = source.value
    if prefix or not isinstance(source, ast.Name) or max(len(source.id), len(display.value.id)) > 64:
        return None
    return dict(info, source=source.id)


def _displayed_reader(statements):
    """Find a direct call displayed either inline or through its assigned name."""
    if not statements or not isinstance(statements[-1], ast.Expr):
        return None
    display = statements[-1].value
    if isinstance(display, ast.Call):
        return display
    if isinstance(display, ast.Name) and len(statements) > 1:
        previous = statements[-2]
        if (isinstance(previous, ast.Assign) and len(previous.targets) == 1
                and isinstance(previous.targets[0], ast.Name)
                and previous.targets[0].id == display.id):
            return previous.value


def _api_name(node, modules):
    name = _qualified(node.func)
    if not name:
        return None
    root, _, suffix = name.partition(".")
    if module := modules.get(root):
        return f"{module}.{suffix}" if suffix else module


def _is_csv_reader(node, qualified):
    if qualified in ("spectrochempy.read_csv", "spectrochempy.csv.read"):
        return True
    return (qualified == "spectrochempy.read" and len(node.args) == 1
            and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)
            and node.args[0].value.lower().endswith(".csv"))


def _is_kinetic_profile(value, modules):
    if not isinstance(value, ast.Call) or _api_name(value, modules) not in (
        "spectrochempy.analysis.constraints.ModelProfile", "spectrochempy.constraints.ModelProfile",
    ):
        return False
    keywords = {kw.arg: kw.value for kw in value.keywords}
    profile = value.args[0] if value.args else keywords.get("profile")
    callback = value.args[2] if len(value.args) > 2 else keywords.get("model")
    return (isinstance(profile, ast.Constant) and profile.value == "C"
            and (_qualified(callback) or "").endswith(".fit_to_concentrations"))


def analyze(cells):
    if not isinstance(cells, list) or len(cells) > 1000 or any(
        not isinstance(s, str) or len(s) > 64000 for s in cells
    ) or sum(map(len, cells)) > 500000:
        raise ValueError("Invalid notebook")
    models, origins, latest, fits = {}, {}, {}, []

    # Edges describe source-level references, never kernel state or observed provenance.
    sources, operations, phases = {}, {}, {}
    modules = {"scp": "spectrochempy"}

    numpy_aliases = set()
    kinetic_profiles = set()
    functions = {}
    remaining = 2000

    def is_kinetic_profile(value):
        if isinstance(value, ast.Name):
            return value.id in kinetic_profiles
        return _is_kinetic_profile(value, modules)

    def uses_kinetic_constraint(constructor):
        return any(kw.arg == "constraints" and isinstance(kw.value, (ast.List, ast.Tuple))
                   and any(is_kinetic_profile(item) for item in kw.value.elts)
                   for kw in constructor.keywords)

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
                if len(targets) > 1:
                    detail["outputs"] = [t[:64] for t in targets[:8]]
            if method == "pk" and not definition and (phase := _phase_input(node, modules)):
                detail["phase_input"] = phase
            if method.startswith("plot") or method == "multiplot":
                if method in ("plot", "plot_multiple") and isinstance(node.func, ast.Attribute):
                    _plot_hints(node, modules, detail, phases)
                for kw in node.keywords:
                    title = kw.value
                    if (kw.arg == "title" and isinstance(title, ast.Constant)
                            and isinstance(title.value, str) and title.lineno == title.end_lineno):
                        detail["title_span"] = [title.lineno, title.col_offset, title.end_col_offset]
            # Only suggest a coordinate factory when the caller already requests a Coord.
            if (node is value and detail["name"] == "scp.Coord" and "scp" in modules
                    and len(node.args) == 1 and isinstance(node.args[0], ast.Call)
                    and all(k.arg in ("title", "units") for k in node.keywords)):
                inner = node.args[0]
                if (isinstance(inner.func, ast.Attribute) and inner.func.attr == "linspace"
                        and isinstance(inner.func.value, ast.Name) and inner.func.value.id in numpy_aliases
                        and len(inner.args) in (2, 3) and not inner.keywords
                        and all(_numeric(arg) is not None for arg in inner.args)):
                    detail["coordinate_factory"] = True
            if definition:
                detail["definition"] = definition
            if repeated:
                detail["repeated"] = True
            if node is value and not definition:
                detail.update(_context(node, method, literals))
            api = _api_name(node, modules) if not definition else None
            if api == "spectrochempy.ActionMassKinetics":
                detail["kinetic_model"] = True
            if _is_csv_reader(node, api):
                detail["csv_reader"] = True
                if node is displayed_reader:
                    detail["csv_display"] = True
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
        numpy_aliases.discard(name)
        kinetic_profiles.discard(name)
        modules.pop(name, None)
        functions.pop(name, None)
        sources.pop(name, None)
        phases.pop(name, None)
        models.pop(name, None)
        latest.pop(name, None)
        origins.pop(name, None)
        for previous in current:
            if previous["variable"] == name:
                previous["variable"] = None

    def visit(statements):
        previous = None
        for stmt in statements:
            # Resolve only a contiguous run of plain literals in this scope.
            if (isinstance(previous, ast.Assign) and len(previous.targets) == 1
                    and isinstance(previous.targets[0], ast.Name)
                    and isinstance(previous.value, (ast.List, ast.Tuple, ast.Dict))
                    and all(isinstance(n, (ast.Constant, ast.List, ast.Tuple, ast.Dict, ast.Load))
                            for n in ast.walk(previous.value))):
                literals[previous.targets[0].id] = previous.value
            else:
                literals.clear()
            previous = stmt
            if isinstance(stmt, (ast.Import, ast.ImportFrom)):
                prefix = (stmt.module or "") + "." if isinstance(stmt, ast.ImportFrom) else ""
                for alias in stmt.names:
                    key = alias.asname or alias.name.split(".")[0]
                    forget(key)
                    module = prefix + alias.name
                    if module == "numpy" and isinstance(stmt, ast.Import):
                        numpy_aliases.add(key)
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
                model = models.get(owner)
                if model is None:
                    method = _constructor(receiver) if "scp" in modules else None
                    model = (method, index, receiver, method == "MCRALS" and uses_kinetic_constraint(receiver))
                if call.func.attr in ("fit", "fit_transform") and model[0]:
                    args = [*call.args, *(k.value for k in call.keywords)]
                    inputs = {n: origins.get(n) for arg in args for n in _names(arg)}
                    variable = owner or (name if call.func.attr == "fit" else None)
                    fit = dict(simple=bool(call.args and isinstance(call.args[0], ast.Name)),
                               method=model[0][:80], constructor=model[1], index=index,
                               inputs=list(inputs.items())[:12], inspect=[], variable=variable,
                               result_only=bool(result and not owner))
                    constructor = model[2]
                    if model[3]:
                        fit["kinetic_constraint"] = True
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
            kinetic_profile = name and is_kinetic_profile(value)
            method = _constructor(value) if name and "scp" in modules else None
            kinetic_constraint = method == "MCRALS" and uses_kinetic_constraint(value)
            for target in targets:
                if not isinstance(target, ast.Subscript):
                    for key in _names(target):
                        forget(key)
                        origins[key] = index
            if (name and isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute)
                    and value.func.attr == "pk" and (phase := _phase_input(value, modules))
                    and "phc0" in phase["values"] and phase["values"].get("phc1", 0) == 0):
                phases[name] = phase["values"]["phc0"]
            if alias:
                modules[name] = alias
            for key in tracked:
                sources[key] = index
            if kinetic_profile:
                kinetic_profiles.add(name)
            if method and "scp" in modules:
                models[name] = (method, index, value, kinetic_constraint)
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

    assignments = {}
    for index, source in enumerate(cells):
        current = []
        literals = {}
        if not source.strip():
            continue
        try:
            tree = ast.parse(source)
            displayed_reader = _displayed_reader(tree.body)
            visit(tree.body)
            if (rows := _assignment_lines(tree.body)):
                assignments[str(index)] = rows
            item = operations.get(index)
            if item and "fft" in item["calls"] and (info := _fft_input(tree.body)):
                item["fft_input"] = info
        except (SyntaxError, RecursionError, OverflowError):
            functions.clear()
            # A display magic does not change module aliases or undo shadowing.
            # A namespace reset does invalidate known imports.
            if re.search(r"(?m)^\s*%reset(?:\s|$)", source):
                modules.clear()
            sources.clear()
            models.clear()
            kinetic_profiles.clear()
            latest.clear()
            origins.clear()
        for item in current:
            if not re.fullmatch(r"[A-Za-z_]\w{0,79}", item["variable"] or "", re.ASCII):
                item["variable"] = None
    for item in operations.values():
        item["parents"] = sorted(item["parents"])[:64]
    return {"fits": fits, "operations": list(operations.values()), "assignments": assignments}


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
