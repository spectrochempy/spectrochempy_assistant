"""Wait for the local server and the end of its protected startup."""

import time
from pathlib import Path

from scpy_installer import launcher


def wait_for_jupyter(root, process, started, *, timeout=120):
    deadline = time.monotonic() + timeout
    url = launcher.wait_for_jupyter(root, process, started, timeout=timeout)
    lock = Path(root) / launcher.WORKSPACE_OPERATION_LOCK
    # The controller can see HTTP readiness before start.py has observed it.
    # A subsequent managed launch needs the shared lock to be available.
    while lock.exists():
        if process.poll() is not None:
            raise RuntimeError("JupyterLab stopped during startup. See logs/jupyter.log.")
        if time.monotonic() >= deadline:
            raise TimeoutError("JupyterLab is still starting. See logs/jupyter.log; it has been left running.")
        time.sleep(0.05)
    return url
