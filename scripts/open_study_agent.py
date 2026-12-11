"""Prototype a local agent session bound to one saved Assistant study."""

import argparse
import json
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scpy_installer.external_agent import AGENTS, StudyContext, agent_command, serve


def choose(available):
    if not available:
        raise ValueError("No compatible terminal agent found. Configure Codex or Claude Code first.")
    if len(available) == 1:
        return next(iter(available))
    if not sys.stdin.isatty():
        raise ValueError("Choose an agent explicitly with --agent.")
    names = list(available)
    for index, name in enumerate(names, start=1):
        print(f"{index}. {AGENTS[name]}")
    value = input("Open in an agent… [Enter to cancel] ").strip()
    if not value:
        return None
    if not value.isdecimal() or not 1 <= int(value) <= len(names):
        raise ValueError("Choose one of the listed agents.")
    return names[int(value) - 1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True, help="JupyterLab workspace directory")
    parser.add_argument("--study", required=True, help="Study path, for example studies/example-ftir-study")
    parser.add_argument("--agent", choices=AGENTS)
    parser.add_argument("--preview", action="store_true", help="Print the context locally without starting an agent")
    parser.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--study-id", help=argparse.SUPPRESS)
    args = parser.parse_args()
    binding = StudyContext(args.workspace, args.study, args.study_id)
    if args.serve:
        serve(binding)
        return 0
    if args.preview:
        print(json.dumps(binding.snapshot(), indent=2, ensure_ascii=False))
        return 0

    root = binding.folder.parent.parent.parent
    env = os.environ.copy()
    paths = [root / "connectors" / "bin", root / "connectors" / "npm" / "node_modules" / ".bin"]
    env["PATH"] = os.pathsep.join([*(str(path) for path in paths), env.get("PATH", "")])
    suffix = ".exe" if sys.platform == "win32" else ""
    available = {name: executable for name in AGENTS
                 if (executable := shutil.which(name + suffix, path=env["PATH"]))}
    name = args.agent or choose(available)
    if name is None:
        return 0
    if name not in available:
        raise ValueError(f"{AGENTS[name]} is not available in this workspace or on PATH.")
    if not sys.stdin.isatty():
        raise ValueError("Open the agent from an interactive terminal.")
    if importlib.util.find_spec("mcp") is None:
        raise ValueError("The launch Python needs the MCP SDK (package mcp).")

    module_args = [str(Path(__file__).resolve()), "--workspace", str(args.workspace.resolve()),
                   "--study", args.study, "--study-id", binding.identity, "--serve"]
    python_path = env.get("PYTHONPATH")
    server_env = {}
    if python_path:
        server_env["PYTHONPATH"] = os.pathsep.join(
            str(Path(p).resolve()) for p in python_path.split(os.pathsep)
        )
    command = agent_command(name, available[name], [sys.executable, *module_args], server_env)
    print(f"{AGENTS[name]} · {args.study} · MCP tool: get_study_context", file=sys.stderr)
    return subprocess.run(command, cwd=binding.folder, env=env, check=False).returncode


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, ImportError) as error:
        print(f"Open in an agent: {error}", file=sys.stderr)
        raise SystemExit(2)
