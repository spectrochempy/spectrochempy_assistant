"""Static, best-effort fit suggestions in notebook order. Never evaluate source."""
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


def analyze(cells):
    if not isinstance(cells, list) or len(cells) > 1000 or any(
        not isinstance(s, str) or len(s) > 64000 for s in cells
    ) or sum(map(len, cells)) > 500000:
        raise ValueError("Invalid notebook")
    models, origins, latest, fits = {}, {}, {}, []

    def forget(name):
        models.pop(name, None)
        latest.pop(name, None)
        origins.pop(name, None)
        for previous in current:
            if previous["variable"] == name:
                previous["variable"] = None

    def visit(statements):
        for stmt in statements:
            if isinstance(stmt, ast.With):
                for item in stmt.items:
                    for name in _names(item.optional_vars):
                        forget(name)
                visit(stmt.body)
                continue
            if isinstance(stmt, ast.AugAssign) and isinstance(stmt.target, ast.Name):
                forget(stmt.target.id)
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
                model = models.get(owner) or (_constructor(receiver), index)
                if call.func.attr in ("fit", "fit_transform") and model[0]:
                    args = [*call.args, *(k.value for k in call.keywords)]
                    inputs = {n: origins.get(n) for arg in args for n in _names(arg)}
                    variable = owner or (name if call.func.attr == "fit" else None)
                    fit = dict(simple=bool(call.args and isinstance(call.args[0], ast.Name)),
                               method=model[0][:80], constructor=model[1], index=index,
                               inputs=list(inputs.items())[:12], inspect=[], variable=variable,
                               result_only=bool(result and not owner))
                elif owner in latest and call.func.attr.startswith(("plot", "transform", "predict")):
                    latest[owner]["inspect"].append(index)
            elif result and isinstance(call, ast.Name) and call.id in latest:
                latest[call.id]["inspect"].append(index)
            for target in targets:
                if not isinstance(target, ast.Subscript):
                    for key in _names(target):
                        forget(key)
                        origins[key] = index
            if name and (method := _constructor(value)):
                models[name] = (method, index)
            if fit:
                if fit["variable"] == "_" or (owner and owner == name and (result or call.func.attr != "fit")):
                    fit["variable"] = None
                if fit["variable"]:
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
            models.clear()
            latest.clear()
            origins.clear()
        for item in current:
            if not re.fullmatch(r"[A-Za-z_]\w{0,79}", item["variable"] or "", re.ASCII):
                item["variable"] = None
    return {"fits": fits}
