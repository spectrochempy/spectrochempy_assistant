"""Local software snapshots. User notebooks, data and account stores stay untouched."""

import hashlib
import json
import os
import shutil
import uuid
from datetime import UTC
from datetime import datetime
from pathlib import Path

from scpy_installer.core import MARKER
from scpy_installer.core import read_installation

KIND = "spectrochempy-software-snapshot-v1"
COMPONENTS = ("env", "connectors", "config/jupyter/jupyter_server_config.py", "config/jupyter/labconfig", "start.py", "SOURCE.json", "requirements-installed.txt", "local-ai/config.json", MARKER)


def _store(root):
    store = root / "backups"
    if store.is_symlink():
        raise ValueError("The backups folder must not be a symbolic link")
    store.mkdir(mode=0o700, exist_ok=True)
    return store


def _digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _files(directory):
    result = {}
    for path in sorted(directory.rglob("*")):
        name = path.relative_to(directory).as_posix()
        if path.is_symlink():
            result[name] = {"link": os.readlink(path)}
        elif path.is_file():
            result[name] = {"sha256": _digest(path)}
    return result


def _copy(source, target):
    if source.is_symlink():
        raise ValueError(f"Managed component must not be a symbolic link: {source.name}")
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.is_dir():
        shutil.copytree(source, target, symlinks=True)
    else:
        shutil.copy2(source, target)


def _capacity(root, paths):
    size = sum(p.stat().st_size for parent in paths for p in ([parent] if parent.is_file() else parent.rglob("*")) if p.is_file() and not p.is_symlink())
    if shutil.disk_usage(root).free < size + 64 * 1024 * 1024:
        raise OSError("Not enough free disk space for a verified software snapshot")


def create_snapshot(root, label, *, emit=print):
    root, installation = read_installation(root)
    store = _store(root)
    if installation.get("status") != "ready":
        raise ValueError("Choose a ready workspace")
    components = [name for name in COMPONENTS if (root / name).exists()]
    if any(not (root / name).resolve().is_relative_to(root) for name in components):
        raise ValueError("Managed component must not be a symbolic link outside the workspace")
    _capacity(root, [root / name for name in components])
    identifier = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]
    work = store / (".pending-" + identifier)
    work.mkdir(mode=0o700)
    emit("Saving a verified software restore point before updating...")
    try:
        for name in components:
            _copy(root / name, work / "software" / name)
        files = _files(work / "software")
        # Compare actual source files, including symlink targets, with the copy.
        expected = {}
        for name in components:
            source = root / name
            if source.is_dir():
                expected.update({name + "/" + key: value for key, value in _files(source).items()})
            else:
                expected[name] = {"sha256": _digest(source)}
        if files != expected:
            raise RuntimeError("Software changed while the restore point was being copied")
        manifest = {"kind": KIND, "id": identifier, "workspace_id": installation["id"], "root": str(root), "label": label,
                    "created": datetime.now(UTC).isoformat(), "components": components, "files": files}
        (work / "snapshot.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        work.rename(store / identifier)
    except BaseException:
        shutil.rmtree(work)
        raise
    emit(f"Restore point ready: {identifier}. Notebooks and data are excluded.")
    return identifier


def list_snapshots(root):
    root, installation = read_installation(root)
    result = []
    for path in _store(root).glob("*/snapshot.json"):
        if path.parent.name.startswith(".") or path.parent.is_symlink():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if data.get("kind") == KIND and data.get("workspace_id") == installation["id"] and data.get("root") == str(root):
            result.append({key: data[key] for key in ("id", "label", "created")})
    return sorted(result, key=lambda item: item["created"], reverse=True)


def _validate(root, identifier):
    if not identifier or Path(identifier).name != identifier or identifier.startswith("."):
        raise ValueError("Choose a known restore point")
    if identifier not in {item["id"] for item in list_snapshots(root)}:
        raise ValueError("Restore point does not belong to this workspace")
    directory = _store(root) / identifier
    if directory.is_symlink():
        raise ValueError("Restore point must not be a symbolic link")
    data = json.loads((directory / "snapshot.json").read_text(encoding="utf-8"))
    if not set(data["components"]) <= set(COMPONENTS) or _files(directory / "software") != data["files"]:
        raise ValueError("Restore point failed integrity verification; nothing was changed")
    return directory, data


def restore_snapshot(root, identifier, *, emit=print, verify=None):
    from scpy_installer.core import CommandRunner
    from scpy_installer.launcher import python_path
    from scpy_installer.launcher import workspace_environment
    from scpy_installer.restart import running_servers

    root, _ = read_installation(root)
    lock = root / ".connectors-install.lock"
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError("Another workspace extension operation is already running") from None
    transaction = None
    preserve = False
    changed = []
    try:
        if running_servers(root):
            raise ValueError("Stop JupyterLab before restoring software")
        directory, snapshot = _validate(root, identifier)
        _capacity(root, [directory / "software"])
        transaction = _store(root) / (".restore-" + uuid.uuid4().hex)
        transaction.mkdir(mode=0o700)
        emit("Preparing the previous software environment; notebooks and data are kept...")
        for name in snapshot["components"]:
            _copy(directory / "software" / name, transaction / "prepared" / name)
        for name in COMPONENTS:
            target = root / name
            if target.is_symlink() or not target.resolve().is_relative_to(root):
                raise ValueError("Managed component must not be a symbolic link")
        for name in COMPONENTS:
            target = root / name
            old = transaction / "current" / name
            old.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                target.rename(old)
            changed.append(name)
            prepared = transaction / "prepared" / name
            if prepared.exists():
                prepared.rename(target)
        if verify:
            verify(root)
        else:
            CommandRunner(root, emit=emit).run_command(
                [python_path(root), "-c", "import spectrochempy, jupyterlab; print('Restored Python environment is usable')"], workspace_environment(root))
        emit("Previous software restored. Notebooks, data and account settings were kept.")
    except BaseException:
        try:
            for name in reversed(changed):
                target = root / name
                if target.is_dir():
                    shutil.rmtree(target)
                elif target.exists():
                    target.unlink()
                old = transaction / "current" / name
                if old.exists():
                    old.rename(target)
        except BaseException as exc:
            preserve = True
            raise RuntimeError(f"Restore interrupted. Recovery files were retained in {transaction}; do not delete them.") from exc
        raise
    finally:
        if transaction and not preserve:
            shutil.rmtree(transaction)
        lock.rmdir()
