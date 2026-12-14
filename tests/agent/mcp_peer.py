"""Run the production MCP server against an isolated diagnostic fixture."""

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from scpy_installer.connected_agent import serve_connection

mode, behavior, trace = sys.argv[1:]
trace = Path(trace)
trace.write_text(json.dumps({
    "pid": os.getpid(),
    "inherited": sorted(set(os.environ) & {"OPENAI_API_KEY", "MISTRAL_API_KEY", "PYTHONPATH", "SENTINEL_SECRET"}),
    "display": os.getenv("DISPLAY"),
    "wayland": os.getenv("WAYLAND_DISPLAY"),
    "reset": os.getenv("PYINSTALLER_RESET_ENVIRONMENT"),
}), encoding="utf-8")
print("private server stderr", file=sys.stderr, flush=True)


class Endpoint:
    def connect(self):
        if behavior == "disabled":
            raise RuntimeError("Private path or token from the project relay")
        return {"status": "connected", "workspace_selected": behavior != "no-workspace",
                "mode": "saved" if mode == "project-saved" else "jupyterlab"}

    def request(self, action, **args):
        with trace.open("a", encoding="utf-8") as file:
            file.write("\n" + json.dumps({"action": action, **args}))
        if action == "connect":
            if behavior == "not-running":
                raise RuntimeError("Private failure from an unavailable Desktop relay")
            return self.connect()
        if action == "get_active_context":
            return {"notebook": "private notebook from the Desktop relay"}
        if action == "list_studies":
            study = {"study_id": "synthetic-id", "name": "alias", "title": "Private study"}
            if behavior == "duplicate":
                return {"studies": [study, {**study, "name": "other-folder"}]}
            if behavior == "malformed-list":
                return {"studies": "private invalid payload"}
            if behavior == "invalid-entry":
                return {"studies": [study, {"study_id": []}]}
            if behavior == "legacy-entry":
                return {"studies": [{"study_id": None}, study]}
            return {"studies": [study]}
        if action == "get_agent_capabilities":
            if behavior == "revoked":
                raise RuntimeError("Private path or token from the project relay")
            if behavior == "timeout":
                time.sleep(60)
            live = mode == "project-live"
            scoped = "study_id" in args
            assert args == ({"study_id": "synthetic-id"} if live and scoped else {"handle": None})
            result = {"saved_context": True, "live_notebook": live and behavior != "wrong-live"}
            if scoped and behavior != "missing-document":
                result["document"] = "unshared"
            return result
        raise AssertionError(f"Unexpected diagnostic call: {action}")


serve_connection(Endpoint(), desktop=mode == "desktop", live=mode != "project-saved")
