"""Opt-in real uv/JupyterLab/NMR update and offline rollback on a synthetic workspace."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from scpy_installer import core, recovery, scientific_updates
from scpy_installer.launcher import python_path, workspace_environment
from scpy_installer.management import inspect_extensions, normalize
from scpy_installer.save_bridge import ensure_save_bridge

BASELINE = os.environ.get("SCPY_RECOVERY_NMR_BASELINE")
TARGET = os.environ.get("SCPY_RECOVERY_NMR_TARGET")


@pytest.mark.skipif(not (BASELINE and TARGET), reason="set both SCPY_RECOVERY_NMR version variables")
def test_real_scientific_profile_recovery(tmp_path, monkeypatch):
    assert BASELINE != TARGET
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    monkeypatch.setenv("DOC_BUILDING", "1")
    monkeypatch.setenv("MPLBACKEND", "Agg")
    monkeypatch.setenv("OPENBLAS_NUM_THREADS", "1")
    monkeypatch.setenv("OMP_NUM_THREADS", "1")
    root = tmp_path.resolve() / "Workspace synthétique" / "SpectroChemPy Software Profile"
    for folder in ("logs", "checks", "workspace/studies/example", "config/jupyter/lab/user-settings"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    marker = {"kind": core.KIND, "id": "a" * 32, "root": str(root), "status": "ready"}
    (root / core.MARKER).write_text(json.dumps(marker), encoding="utf-8")
    user_files = {
        "workspace/keep.ipynb": b"synthetic notebook",
        "workspace/studies/example/study.json": b'{"test": true}',
        "workspace/studies/example/data.bin": bytes(range(255)),
        "config/jupyter/lab/user-settings/provider.json": b'{"account": "synthetic"}',
    }
    for path, data in user_files.items():
        (root / path).write_bytes(data)

    profile = json.loads((core.ASSETS / "profile.json").read_text(encoding="utf-8"))
    uv = Path(os.environ["SCPY_RECOVERY_UV"]) if "SCPY_RECOVERY_UV" in os.environ else core.uv_binary()
    python = python_path(root)
    env = workspace_environment(root)
    env.update(UV_CACHE_DIR=str(root / "cache"), UV_PYTHON_INSTALL_DIR=str(root / "python"))
    subprocess.run([uv, "--no-config", "python", "install", "3.13", "--no-bin", "--no-registry"], env=env, check=True)
    subprocess.run([uv, "--no-config", "venv", "--managed-python", "--python", "3.13", root / "env"], env=env, check=True)
    requirements = [spec for spec in profile["base"] if not spec.startswith("spectrochempy==")]
    requirements.append("spectrochempy==" + os.environ.get(
        "SCPY_RECOVERY_CORE", next(spec.split("==")[1] for spec in profile["base"] if spec.startswith("spectrochempy==")),
    ))
    subprocess.run([uv, "--no-config", "pip", "install", "--python", python, *requirements,
                    f"spectrochempy-nmr=={BASELINE}"], env=env, check=True)
    ensure_save_bridge(root, uv=uv, env=env)
    subprocess.run([python, "--version"], env=env, check=True)
    print(f"Workspace length={len(str(root))}")

    exercise_profile(root, uv, env, monkeypatch, user_files)


def exercise_profile(root, uv, env, monkeypatch, user_files):
    python = python_path(root)

    def versions(lock=None):
        return {normalize(item["name"]): item["version"] for item in inspect_extensions(root, lock=lock)["packages"]}

    def smoke(*, kernel=False):
        subprocess.run([python, "-m", "jupyterlab", "--version"], env=env, check=True, timeout=60)
        subprocess.run(
            [python, "-c", (
                "import spectrochempy as scp, nmrglue, jupyterlab; "
                "assert scp.nmr is not None"
            )], cwd=root, env=env, check=True, timeout=90,
        )
        if kernel:
            subprocess.run(
                [python, "-c", """
from nbclient import NotebookClient
from nbformat.v4 import new_code_cell, new_notebook

cell = new_code_cell('import sys; assert sys.version_info[:2] == (3, 13)')
NotebookClient(new_notebook(cells=[cell]), kernel_name="python3", timeout=60).execute()
"""], cwd=root, env=env, check=True, timeout=120,
            )

    initial = versions()
    assert initial["spectrochempy-nmr"] == BASELINE
    print({name: initial[name] for name in ("spectrochempy", "spectrochempy-nmr", "nmrglue-ng", "jupyterlab")})
    smoke()
    original = recovery.create_snapshot(root, "Scientific profile baseline")
    verify_command = core.CommandRunner.run_command

    def fail_update(self, command, env, **kwargs):
        if "pip" in command and "check" in command and versions(root / recovery.LOCK)["spectrochempy-nmr"] == TARGET:
            raise RuntimeError("intentional post-install verification failure")
        return verify_command(self, command, env, **kwargs)

    # The update, resolver, package installation and rollback all use the real
    # environment. This hook fails verification only after observing the new version.
    selections = {"spectrochempy-nmr": {"channel": "pinned", "version": TARGET}}
    with monkeypatch.context() as inject:
        inject.setattr(core.CommandRunner, "run_command", fail_update)
        with pytest.raises(RuntimeError, match="intentional post-install"):
            scientific_updates.update_scientific(root, selections, uv=uv)
    assert versions() == initial
    smoke()
    baseline_tree = root / "backups" / original / "software"
    assert recovery._inventory(root, ["env"])[0] == recovery._inventory(baseline_tree, ["env"])[0]

    scientific_updates.update_scientific(root, selections, uv=uv)
    updated = versions()
    assert updated["spectrochempy-nmr"] == TARGET
    if expected := os.environ.get("SCPY_RECOVERY_NMRGLUE_TARGET"):
        assert updated["nmrglue-ng"] == expected
    monkeypatch.setenv("UV_OFFLINE", "1")
    recovery.restore_snapshot(root, original, uv=uv)
    assert versions() == initial
    assert recovery._inventory(root, ["env"])[0] == recovery._inventory(baseline_tree, ["env"])[0]
    assert {path: (root / path).read_bytes() for path in user_files} == user_files
    smoke(kernel=True)
