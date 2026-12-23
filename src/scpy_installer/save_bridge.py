"""Install the bundled prebuilt save bridge in the workspace Python only."""

import base64
import hashlib
from io import BytesIO
import json
import re
import zipfile
from pathlib import Path

from scpy_installer.launcher import python_path

NAME = "scpy_installer_jupyter_bridge"
ASSETS = Path(__file__).parent / "assets" / "save_bridge"


def bridge_files():
    files = {"scpy_installer_save_bridge/__init__.py": (ASSETS / "__init__.py").read_bytes()}
    files["scpy_installer_save_bridge/notebook_save.py"] = (Path(__file__).parent / "notebook_save.py").read_bytes()
    files["scpy_installer_save_bridge/restart.html"] = (ASSETS / "restart.html").read_bytes()
    for name in ("api_lookup", "phase_preview", "study_files", "study_project", "study_decisions", "study_variants", "notebook_analysis", "https", "gallery_catalog", "trial_diagnostics", "assistant_service", "desktop_examples", "guide_service",
                 "mcp_connection", "active_context", "standalone", "external_agent", "project_evidence",
                 "connected_agent", "standalone_agent", "jupyter_notebook_agent"):
        files[f"scpy_installer_save_bridge/{name}.py"] = (Path(__file__).parent / (name + ".py")).read_bytes()
    guide_assets = Path(__file__).parent / "assets/workflow_guides"
    for path in sorted(guide_assets.rglob("*")):
        if path.is_file():
            relative = path.relative_to(guide_assets).as_posix()
            files[f"scpy_installer_save_bridge/workflow_guides/{relative}"] = path.read_bytes()
    assets = Path(__file__).parent / "assets"
    files["scpy_installer_save_bridge/project_assets/AGENTS.md"] = (assets / "AGENTS.md").read_bytes()
    for path in sorted((assets / "skills").rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            relative = path.relative_to(assets).as_posix()
            files[f"scpy_installer_save_bridge/project_assets/{relative}"] = path.read_bytes()
    for path in sorted((ASSETS / "labextension").rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            relative = path.relative_to(ASSETS / "labextension").as_posix()
            files[f"DATA/share/jupyter/labextensions/scpy-installer-save-bridge/{relative}"] = path.read_bytes()
    if not any(path.endswith("package.json") for path in files):
        raise RuntimeError("The JupyterLab save bridge has not been built")
    files["DATA/etc/jupyter/jupyter_server_config.d/scpy-installer-save-bridge.json"] = json.dumps({"ServerApp": {"jpserver_extensions": {"scpy_installer_save_bridge": True}}}).encode()
    return files


def bridge_version():
    files = bridge_files()
    digest = hashlib.sha256()
    for name, value in sorted(files.items()):
        digest.update(name.encode())
        digest.update(value)
    return "0.1.0+" + digest.hexdigest()[:12]


def make_wheel(directory, *, standalone=False, release_version=None):
    if release_version is not None and (
        not standalone or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:(?:a|b|rc)[0-9]+)?", release_version)
    ):
        raise ValueError("Choose a canonical release version for the standalone extension")
    files = bridge_files()
    version = release_version if release_version is not None else bridge_version()
    name = "spectrochempy_assistant_lab" if standalone else NAME
    stem = f"{name}-{version}"
    info = stem + ".dist-info"
    files = {name.replace("DATA/", stem + ".data/data/", 1) if name.startswith("DATA/") else name: value for name, value in files.items()}
    lab_requirement = "jupyterlab>=4.6,<4.7" if standalone else "jupyterlab>=4.6,<5"
    metadata = f"Metadata-Version: 2.1\nName: {name.replace('_', '-')}\nVersion: {version}\nRequires-Python: >=3.11\nRequires-Dist: jupyter-server>=2.13,<3\nRequires-Dist: {lab_requirement}\n"
    if standalone:
        metadata += "Summary: SpectroChemPy studies and scientific guides for JupyterLab\nLicense: CECILL-B\nRequires-Dist: spectrochempy>=1.4,<2\nRequires-Dist: ipykernel>=6,<8\nProvides-Extra: mcp\nRequires-Dist: mcp>=1.30,<2; extra == \"mcp\"\n"
        files[info + "/LICENSE"] = (Path(__file__).resolve().parents[2] / "LICENSE").read_bytes()
    files[info + "/METADATA"] = metadata.encode()
    if standalone:
        files[info + "/entry_points.txt"] = b"[console_scripts]\nspectrochempy-assistant-project = scpy_installer_save_bridge.standalone:main\n"
    files[info + "/WHEEL"] = b"Wheel-Version: 1.0\nGenerator: SpectroChemPy Workspace Installer\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
    rows = []
    for name, value in files.items():
        digest = base64.urlsafe_b64encode(hashlib.sha256(value).digest()).decode().rstrip("=")
        rows.append(f"{name},sha256={digest},{len(value)}")
    rows.append(f"{info}/RECORD,,")
    files[info + "/RECORD"] = ("\n".join(rows) + "\n").encode()
    from scpy_installer.recovery import replace_metadata

    directory.mkdir(parents=True, exist_ok=True)
    wheel = directory / (stem + "-py3-none-any.whl")
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, value in files.items():
            archive.writestr(name, value)
    replace_metadata(wheel.absolute(), buffer.getvalue())
    return wheel


def ensure_save_bridge(root, *, uv=None, runner=None, env=None):
    from scpy_installer.core import CommandRunner
    from scpy_installer.core import clean_environment
    from scpy_installer.core import uv_binary
    from scpy_installer.recovery import managed_directory, open_operation_log

    env = dict(env or clean_environment())
    env["UV_CACHE_DIR"] = str(root / "cache")
    if runner is None:
        with open_operation_log(root, "save-bridge.log") as log:
            return ensure_save_bridge(root, uv=uv, runner=CommandRunner(root, emit=lambda line: None, log=log), env=env)
    version = bridge_version()
    command = "from importlib import metadata\ntry: print(metadata.version('scpy-installer-jupyter-bridge'))\nexcept metadata.PackageNotFoundError: print('')"
    installed = runner.run_command([python_path(root), "-c", command], env, capture=True).strip()
    if installed == version:
        return None
    wheel = make_wheel(managed_directory(root, "cache", "save-bridge", create=True))
    runner.run_command([uv or uv_binary(), "--no-config", "pip", "install", "--no-deps", "--python", python_path(root), wheel], env)
    return None
