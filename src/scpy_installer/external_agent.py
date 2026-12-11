"""Read-only MCP context for a local terminal agent bound to one study."""

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from scpy_installer.active_context import ActiveContextService
from scpy_installer.assistant_service import StudyService
from scpy_installer.connection import terminal_command
from scpy_installer.core import clean_environment
from scpy_installer.guide_service import GuideService
from scpy_installer.launcher import workspace_environment
from scpy_installer.management import connector_state

AGENTS = {"codex": "Codex", "claude": "Claude Code"}
SERVER = "spectrochempy_study"


class StudyContext:
    def __init__(self, workspace, study, identity=None):
        self.guides = GuideService(StudyService(workspace))
        self.study = study
        self.folder = self.guides._study(study)
        self.identity = self._identity()
        if identity is not None and self.identity != identity:
            raise ValueError("This study has changed. Open a new agent session for it.")
        self.context = ActiveContextService(self.guides)

    def _identity(self):
        folder = self.guides._study(self.study)
        self.guides.studies._item(folder)
        identity = json.loads((folder / "study.json").read_text(encoding="utf-8")).get("id")
        if not isinstance(identity, str) or not identity:
            raise ValueError("The study has no saved identity.")
        return identity

    def snapshot(self):
        if self._identity() != self.identity:
            raise ValueError("This study has changed. Open a new agent session for it.")
        item = self.guides.studies._item(self.folder)
        saved = self.context.read_saved(self.study)
        if self._identity() != self.identity:
            raise ValueError("This study changed while reading its context.")
        return {
            "schema_version": 1,
            "study": self.study,
            "study_id": self.identity,
            "notebook": item["notebook"],
            "notes": item["notes"],
            "language": item["language"],
            "selected_source": saved["selected_dataset"],
            "kernel_state": "not_inspected",
            "context_revision": saved["revision"],
            "guides": [
                {"id": guide["id"], "title": guide["title"], "steps": [
                    step["text"] for step in guide["steps"] if step["enabled"]
                ]}
                for guide in saved["guides"]
            ],
            "instructions": (
                "Use the latest user request to decide what to do. The saved source and enabled "
                "steps are reference context for this study. Verify the source before acting, "
                "preserve raw measurements, and ask if the intended input is ambiguous. "
                "Saved context does not establish which objects are loaded or authorize notebook "
                "changes. For an explanation, answer without editing or running cells."
            ),
        }


def serve(binding):
    from mcp.server.fastmcp import FastMCP
    from mcp.types import ToolAnnotations

    server = FastMCP("SpectroChemPy study")

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
    def get_study_context() -> dict:
        """Read the saved scope and steps of this study before working on it."""
        return binding.snapshot()

    server.run(transport="stdio")


def codex_value(value):
    # JSON basic strings and arrays also work in TOML when Unicode is literal
    # and the DEL control character is escaped.
    return json.dumps(value, ensure_ascii=False).replace("\x7f", r"\u007f")


def agent_command(name, executable, server_command, server_env=None):
    python, *module_args = server_command
    server_env = dict(server_env or {})
    if getattr(sys, "frozen", False):
        server_env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    if name == "codex":
        prefix = f"mcp_servers.{SERVER}"
        result = [executable, "-c", f"{prefix}.command={codex_value(python)}",
                  "-c", f"{prefix}.args={codex_value(module_args)}"]
        for key, value in server_env.items():
            result += ["-c", f"{prefix}.env.{key}={codex_value(value)}"]
        return result
    config = {"type": "stdio", "command": python, "args": module_args}
    if server_env:
        config["env"] = server_env
    return [executable, "--mcp-config", json.dumps({"mcpServers": {SERVER: config}})]


def controller_command(action, root, binding, agent=None):
    command = [sys.executable]
    if not getattr(sys, "frozen", False):
        source = str(Path(__file__).resolve().parents[1])
        command += ["-c", (
            f"import sys; sys.path.insert(0, {source!r}); "
            "from scpy_installer.desktop_backend import main; raise SystemExit(main())"
        )]
    command += [action, str(root), "--study", binding.study, "--study-id", binding.identity]
    if agent is not None:
        command += ["--agent", agent]
    return command


def external_agents(root):
    suffix = ".exe" if sys.platform == "win32" else ""
    connectors = root / "connectors"
    search = os.pathsep.join(str(p) for p in (connectors / "bin",
                                              connectors / "npm" / "node_modules" / ".bin"))
    state = connector_state(root)
    if state.get("status") != "ready":
        return {}
    configured = state["agents"]
    commands = {}
    for name in AGENTS:
        if name in configured:
            executable = shutil.which(name + suffix, path=search)
            if executable:
                path = Path(executable).resolve()
                if path.is_relative_to(connectors) and (not suffix or path.suffix.lower() == suffix):
                    commands[name] = executable
    return commands


def start_agent(root, binding, name):
    from importlib.util import find_spec

    if find_spec("mcp") is None:
        raise ValueError("The Desktop MCP runtime is unavailable.")

    env = workspace_environment(root, base=clean_environment())
    if name not in external_agents(root):
        raise ValueError("Choose an installed Codex or Claude Code connector.")
    args = controller_command("agent-session", root, binding, name)
    if getattr(sys, "frozen", False):
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    if sys.platform == "darwin":
        launcher = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".command",
                                             dir=env["JUPYTER_RUNTIME_DIR"], delete=False) as handle:
                launcher = Path(handle.name)
                handle.write("#!/bin/sh\n")
                handle.write('rm -f -- "$0"\n')
                handle.write("export PYINSTALLER_RESET_ENVIRONMENT=1\n")
                handle.write("exec " + shlex.join(args) + "\n")
            launcher.chmod(0o700)
            subprocess.run(["open", "-a", "Terminal", str(launcher)], cwd=binding.folder, env=env,
                           check=True, timeout=15, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        except (OSError, subprocess.SubprocessError) as error:
            if launcher is not None:
                launcher.unlink(missing_ok=True)
            raise ValueError("Could not open macOS Terminal.") from error
        return
    try:
        command, options = terminal_command(args)
        subprocess.Popen(command, cwd=binding.folder, env=env, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, **options)
    except (OSError, RuntimeError) as error:
        raise ValueError("Could not open a supported external terminal.") from error


def run_agent(root, binding, name):
    env = workspace_environment(root, base=clean_environment())
    executable = external_agents(root).get(name)
    if executable is None:
        raise ValueError("This agent connector is no longer available.")
    command = agent_command(name, executable, controller_command("agent-mcp", root, binding))
    print(f"{AGENTS[name]} · {binding.study} · MCP tool: get_study_context", file=sys.stderr)
    if sys.platform == "win32":
        with open("CONIN$", "rb") as input_stream, open("CONOUT$", "wb") as output_stream:
            return subprocess.run(command, cwd=binding.folder, env=env, check=False,
                                  stdin=input_stream, stdout=output_stream, stderr=output_stream).returncode
    return subprocess.run(command, cwd=binding.folder, env=env, check=False).returncode
