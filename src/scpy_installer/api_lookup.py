"""Bounded, read-only SpectroChemPy API lookup for a live notebook kernel.

The kernel runs this through a fixed user expression. It never evaluates
notebook code: static candidates come from Jedi, and runtime metadata is read
only from objects already present in the user namespace with getattr_static.
Jedi may import lazy exports while it resolves a name, and its candidates are
not a public API inventory.
"""

from __future__ import annotations

import inspect
import re
import sys
from importlib.metadata import PackageNotFoundError, version

_TARGET = re.compile(r"[A-Za-z][A-Za-z_0-9]{0,63}(?:\.[A-Za-z][A-Za-z_0-9]{0,63}){0,5}")
_COMPONENT = re.compile(r"[A-Za-z][A-Za-z_0-9]{0,63}")
_SCIENTIFIC_ROOTS = ("spectrochempy", "spectrochempy_nmr")
_MAX_TARGET = 160
_MAX_ENTRIES = 4
_MAX_MEMBERS = 20
_MAX_SIGNATURE = 480
_MAX_SUMMARY = 300
_MAX_PARAMETER = 400
_MAX_DOC = 20000
_MISSING = object()
_LIMITS = (
    "Static candidates may include internal members; inferred signatures may be incomplete.",
    "Public API membership and runtime availability are not verified.",
    "Dynamic attributes such as dataset.fft may be absent or only expose (*args, **kwargs).",
    "Resolving lazy exports with Jedi can import modules in this kernel.",
    "Distribution versions may not identify a source override on sys.path.",
    "Runtime method signatures may still include self.",
    "Member listing is limited to scp names.",
)


def _validate(target, prefix, parameter):
    if not isinstance(target, str) or len(target) > _MAX_TARGET or not _TARGET.fullmatch(target):
        raise ValueError("Use a public dotted name, without private or special names.")
    if prefix is not None and (
        not isinstance(prefix, str) or prefix and not _COMPONENT.fullmatch(prefix)
    ):
        raise ValueError("Use a public Python identifier as the member prefix.")
    if parameter is not None and (
        not isinstance(parameter, str) or not _COMPONENT.fullmatch(parameter)
    ):
        raise ValueError("Use a public Python identifier as the parameter name.")
    if prefix is not None and parameter is not None:
        raise ValueError("Choose members or a parameter, not both.")


def _versions():
    found = {}
    for package in ("spectrochempy", "spectrochempy-nmr", "jedi"):
        try:
            found[package] = version(package)
        except PackageNotFoundError:
            found[package] = None
    return found


def _runtime(namespace, parts):
    if not isinstance(namespace, dict) or parts[0] not in namespace:
        return _MISSING
    value = namespace[parts[0]]
    for part in parts[1:]:
        value = inspect.getattr_static(value, part, _MISSING)
        if value is _MISSING:
            return _MISSING
    return value


def _summary(doc):
    if not isinstance(doc, str):
        return ""
    text = " ".join(doc.strip().split("\n\n", 1)[0].split())
    return text[:_MAX_SUMMARY]


def _runtime_entry(value, target):
    kind = type(value).__name__
    entry = {"symbol": target, "origin": "kernel_namespace", "type": kind[:80]}
    module = inspect.getattr_static(value, "__module__", None)
    if isinstance(module, str):
        entry["module"] = module[:160]
    summary = _summary(inspect.getattr_static(value, "__doc__", None))
    if summary:
        entry["summary"] = summary
    # Do not probe arbitrary instances: a user-defined __signature__ property
    # would run code during a lookup. Classes are kept for constructor help,
    # although a metaclass __signature__ remains a residual dynamic risk.
    if inspect.isroutine(value) or inspect.isclass(value):
        try:
            signature = str(inspect.signature(value, follow_wrapped=False))
        except (TypeError, ValueError):
            signature = None
        if signature:
            entry["signatures"] = [signature[:_MAX_SIGNATURE]]
    return entry


def _project():
    from pathlib import Path

    import jedi

    cwd = Path.cwd().resolve()
    paths = []
    for item in sys.path:
        if not item:
            continue
        try:
            resolved = Path(item).resolve()
        except OSError:
            continue
        if resolved != cwd:
            paths.append(item)
    return jedi.Project(cwd, sys_path=paths, smart_sys_path=False)


def _scientific_name(name):
    return (name.full_name or "").partition(".")[0] in _SCIENTIFIC_ROOTS


def _parameter_excerpt(doc, parameter):
    # NumPy-style docs can describe keyword arguments missing from a signature.
    sections = re.split(r"(?m)^([A-Za-z ]+)\n-{3,}\n", doc)
    for heading, content in zip(sections[1::2], sections[2::2], strict=True):
        if heading not in {"Parameters", "Other Parameters"}:
            continue
        entry = re.search(rf"(?m)^\**{parameter}(?=\s*:|$).*(?:\n[ \t]+[^\n]+)*", content)
        if entry:
            return " ".join(entry.group().split())[:_MAX_PARAMETER]
    return None


def _describe(name, parameter):
    doc = (name.docstring(raw=True) or "")[:_MAX_DOC].strip()
    signatures = [signature.to_string() for signature in name.get_signatures()[:3]]
    entry = {
        "symbol": name.full_name,
        "origin": "jedi_static",
        "signatures": [
            signature if len(signature) <= _MAX_SIGNATURE else signature[: _MAX_SIGNATURE - 1] + "…"
            for signature in signatures
        ],
        "summary": _summary(doc),
    }
    if parameter is not None:
        entry["parameter"] = _parameter_excerpt(doc, parameter)
    return entry


def _static(target, prefix, parameter):
    try:
        import jedi
    except ImportError:
        return None
    expression = target + (f".{prefix}" if prefix is not None else "")
    try:
        script = jedi.Script(f"import spectrochempy as scp\n{expression}", project=_project())
        if prefix is not None:
            names = [name.name for name in script.complete() if not name.name.startswith("_")]
            unique = list(dict.fromkeys(names))
            return {"candidate_members": unique[:_MAX_MEMBERS],
                    "member_count": len(unique), "more": len(unique) > _MAX_MEMBERS}
        names = [name for name in script.infer() if _scientific_name(name)]
        return {"entries": [_describe(name, parameter) for name in names[:_MAX_ENTRIES]]}
    except (ImportError, OSError, ValueError, SyntaxError, AttributeError, TypeError, KeyError):
        # A source name can make Jedi fail; keep the bounded kernel answer.
        return {"error": "Jedi could not resolve this name."}


def lookup(namespace, target, prefix=None, parameter=None):
    """Return bounded API candidates, signatures and docstrings for one name."""
    _validate(target, prefix, parameter)
    result = {
        "target": target,
        "source": "kernel",
        "public_api_verified": False,
        "kernel_python": sys.executable,
        "kernel_prefix": sys.prefix,
        "python": sys.version.split()[0],
        "versions": _versions(),
        "limits": list(_LIMITS),
    }
    if parameter is not None:
        result["requested_parameter"] = parameter

    # Static analysis is only meaningful for the SpectroChemPy namespace;
    # other roots are read from objects already loaded in this kernel.
    static = _static(target, prefix, parameter) if target.split(".")[0] == "scp" else None
    result["jedi_available"] = static is not None
    if static and static.get("error"):
        result["static_error"] = static["error"]
    if prefix is not None:
        members = static.get("candidate_members", []) if static else []
        result.update(
            status="candidates" if members else "unresolved",
            candidate_members=members,
            member_count=static.get("member_count", 0) if static else 0,
            more=static.get("more", False) if static else False,
        )
        return result

    parts = target.split(".")
    runtime = _runtime(namespace, parts)
    result["runtime_resolved"] = runtime is not _MISSING
    # The live object is the more authoritative evidence: keep it when the
    # static candidate list is full.
    entries = [_runtime_entry(runtime, target)] if runtime is not _MISSING else []
    if static:
        entries.extend(static.get("entries", []))
    if runtime is _MISSING:
        if isinstance(namespace, dict) and parts[0] in namespace:
            result["runtime_note"] = (
                "The root is loaded but this path is not statically present; "
                "a dynamic attribute may exist and was not resolved."
            )
        else:
            result["runtime_note"] = "The root is not loaded in this kernel namespace."
    result["status"] = "found" if entries else "unresolved"
    result["entries"] = entries[:_MAX_ENTRIES]
    return result
