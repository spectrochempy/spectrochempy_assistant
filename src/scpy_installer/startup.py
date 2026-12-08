"""Wait for the new local Jupyter server without blocking the GUI thread."""

import json
import time
import urllib.error
import urllib.request
from pathlib import Path


def wait_for_jupyter(root, process, started, *, timeout=120):
    root = Path(root)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("JupyterLab stopped during startup. See logs/jupyter.log.")
        for path in (root / "config" / "runtime").glob("jpserver-*.json"):
            try:
                if path.stat().st_mtime < started:
                    continue
                info = json.loads(path.read_text(encoding="utf-8"))
                if Path(info.get("root_dir", "")).resolve() != (root / "workspace").resolve():
                    continue
                if info.get("hostname") not in {"127.0.0.1", "localhost"} or not isinstance(info.get("port"), int):
                    continue
                password_only = info.get("password") and not info.get("token")
                url = f"http://127.0.0.1:{info['port']}/api" + ("" if password_only else "/status")
                request = urllib.request.Request(url, headers={"Authorization": "token " + info.get("token", "")})  # noqa: S310
                with urllib.request.urlopen(request, timeout=1) as response:  # noqa: S310
                    if response.status == 200:
                        if password_only and not isinstance(json.load(response).get("version"), str):
                            continue
                        return f"http://127.0.0.1:{info['port']}/lab"
            except (OSError, ValueError, urllib.error.URLError):
                continue
        time.sleep(0.25)
    raise TimeoutError("JupyterLab is still starting. See logs/jupyter.log; it has been left running.")
