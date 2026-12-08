"""Read-only checks for the local SpectroChemPy notebook conventions."""

import argparse
import ast
import json
from pathlib import Path


def inspect_cell(cell, index):
    findings = []
    source = cell.get("source", "")
    if isinstance(source, list):
        source = "".join(source)
    if not source.strip():
        return findings
    prefix = f"cell {index}"
    if cell.get("execution_count") is None:
        findings.append(("REVIEW", f"{prefix}: not executed"))
    for output in cell.get("outputs", []):
        if output.get("output_type") == "error":
            findings.append(("ERROR", f"{prefix}: {output.get('ename')}: {output.get('evalue')}"))
    if any(line.lstrip().startswith(("%", "!", "?")) for line in source.splitlines()):
        findings.append(("REVIEW", f"{prefix}: IPython syntax; automatic AST check skipped"))
        return findings
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        findings.append(("ERROR", f"{prefix}:{exc.lineno}: {exc.msg}"))
        return findings
    for node in ast.walk(tree):
        modules = []
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules = [node.module or ""]
        for module in modules:
            if module.split(".")[0] in {"numpy", "matplotlib", "pathlib"}:
                findings.append(("REVIEW", f"{prefix}:{node.lineno}: import {module}; justify the SCP capability gap"))
        if isinstance(node, ast.Attribute) and node.attr == "data":
            findings.append(("REVIEW", f"{prefix}:{node.lineno}: .data access; check whether SCP objects suffice"))
    return findings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("notebook", type=Path)
    parser.add_argument("--strict", action="store_true", help="Return nonzero for review findings too")
    args = parser.parse_args()
    notebook = json.loads(args.notebook.read_text(encoding="utf-8"))
    findings = []
    for index, cell in enumerate(notebook["cells"], start=1):
        if cell.get("cell_type") == "code":
            findings.extend(inspect_cell(cell, index))
    for severity, message in findings:
        print(f"{severity}: {message}")
    if not findings:
        print("OK: no findings in the checked conventions (execution and scientific review remain required).")
    return int(any(severity == "ERROR" or args.strict for severity, _ in findings))


if __name__ == "__main__":
    raise SystemExit(main())
