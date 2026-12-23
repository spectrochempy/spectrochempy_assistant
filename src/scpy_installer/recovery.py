"""Local software snapshots. User notebooks, data and account stores stay untouched."""

import errno
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import uuid
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path

from scpy_installer import recovery_fs as fs
from scpy_installer.core import KIND as INSTALLATION_KIND
from scpy_installer.core import MARKER, read_installation
from scpy_installer.launcher import SOFTWARE_RECOVERY_JOURNAL as JOURNAL
from scpy_installer.launcher import WORKSPACE_OPERATION_LOCK as LOCK

KIND = "spectrochempy-software-snapshot-v1"
COMPONENTS = ("env", "connectors", "config/jupyter/jupyter_server_config.py", "config/jupyter/labconfig", "start.py", "SOURCE.json", "requirements-installed.txt", "local-ai/config.json", MARKER)
IDENTIFIER = re.compile(r"[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}")
TREE_COMPONENTS = {"env", "connectors", "config/jupyter/labconfig"}
RECOVERY_REQUIRED = (
    "Software recovery is incomplete. Keep the backups and staging folders. "
    "See workspace-management.log and contact support before changing or reopening this workspace."
)


class RecoveryRequired(RuntimeError):
    pass


class WorkspaceOperationBusy(ValueError):
    """Another operation owns the workspace lock."""


def _ordinary(path, allowed):
    kind, info = fs.entry(path)
    if kind is not None and kind not in allowed:
        description = "symbolic link" if kind == "symlink" else kind
        raise ValueError(f"Software recovery found an unsupported {description} in a managed path. Use ordinary local folders.")
    return info


def _store(root):
    store = root / "backups"
    _ordinary(store, {"directory"})
    fs.mkdir(store, exist_ok=True)
    return store


def _component(root, name):
    path = root
    for part in name.split("/")[:-1]:
        path /= part
        if _ordinary(path, {"directory"}) is None:
            return None
    target = root / name
    allowed = {"directory"} if name in TREE_COMPONENTS else {"file", "hard link"}
    if _ordinary(target, allowed) is not None:
        return target
    return None


def _components(root):
    return [name for name in COMPONENTS if _component(root, name) is not None]


def _digest(path):
    def hash_file(source):
        with fs.open_file(source, "rb") as handle:
            return hashlib.file_digest(handle, "sha256").hexdigest()
    return fs.call("hash a software file", hash_file, path)


def _link(path, component, name):
    value = fs.call("read a symbolic link", os.readlink, path)
    target = Path(value)
    # uv/venv on POSIX can link the interpreter (and its aliases) to the
    # stable base Python installation used at the original workspace path.
    interpreter = r"python(?:3(?:\.\d+)?)?"
    may_link_base = os.name != "nt" and name == "env" and path.parent == component / "bin" and re.fullmatch(interpreter, path.name)

    def is_base_python(link, destination):
        return (may_link_base and link.parent == component / "bin"
                and re.fullmatch(interpreter, link.name) and destination.is_absolute()
                and re.fullmatch(interpreter, destination.name) and destination.is_file())

    if is_base_python(path, target):
        return value
    unsafe = "Software recovery found an unsafe symbolic link. Use a relative link within the same software component."
    remaining = list(target.parts)
    destination = path.parent
    followed = {path}
    if target.anchor:
        raise ValueError(unsafe)
    while remaining:
        part, *remaining = remaining
        destination = destination.parent if part == ".." else destination / part
        if not destination.is_relative_to(component):
            raise ValueError(unsafe)
        kind, _ = fs.entry(destination)
        if kind == "symlink":
            nested = Path(fs.call("read a symbolic link", os.readlink, destination))
            if not remaining and is_base_python(destination, nested):
                return value
            if nested.anchor or destination in followed:
                raise ValueError(unsafe)
            followed.add(destination)
            destination = destination.parent
            remaining = [*nested.parts, *remaining]
        elif kind != "directory" and (remaining or kind not in {"file", "hard link"}):
            raise ValueError("Software recovery found a dangling or unsupported symbolic link. Repair it before retrying.")
    if fs.entry(destination)[0] == "directory" and (os.name == "nt" or path.is_relative_to(destination)):
        raise ValueError(unsafe)
    return value


def _walk(path, component, name):
    pending = [path]
    while pending:
        path = pending.pop()
        kind, info = fs.entry(path)
        if kind == "symlink":
            yield path, kind, info, _link(path, component, name)
        elif kind in {"file", "hard link", "directory"}:
            yield path, kind, info, None
            if kind == "directory":
                pending.extend(reversed(fs.children(path)))
        elif kind is None:
            raise RuntimeError("Software changed while the restore point was being copied")
        else:
            raise ValueError(f"Software recovery found an unsupported {kind} in a managed component.")


def _inventory(root, components, *, hashes=True):
    files, directories, size = {}, [], 0
    for name in components:
        component = _component(root, name)
        if component is None:
            raise ValueError("Restore point is incomplete. Choose another restore point.")
        for path, kind, info, link in _walk(component, component, name):
            key = path.relative_to(root).as_posix()
            if kind == "directory":
                directories.append(key)
            elif kind == "symlink":
                files[key] = {"link": link}
            else:
                size += info.st_size
                if hashes:
                    files[key] = {"sha256": _digest(path)}
    return files, sorted(directories), size


def _copy(source, target, name=None):
    if name is None:
        name = source.name
    fs.mkdir(target.parent, parents=True, exist_ok=True)
    for path, kind, info, link in _walk(source, source, name):
        destination = target / path.relative_to(source)
        if kind == "directory":
            fs.mkdir(destination)
        elif kind == "symlink":
            fs.call("copy a symbolic link", lambda p, value=link: p.symlink_to(value), destination)
        else:
            fs.call("copy a software file", fs.copy_file, path, destination)


def _capacity(root, size):
    free = fs.call("check available disk space", shutil.disk_usage, root).free
    if free < size + 64 * 1024 * 1024:
        error = OSError(errno.ENOSPC, "Not enough disk space")
        raise fs.FilesystemError("reserve disk space", error, (root,)) from error


def _note(primary, secondary):
    primary.recovery_errors = [*getattr(primary, "recovery_errors", ()), secondary]


def _cleanup(action, primary):
    try:
        action()
    except BaseException as exc:
        if primary is None:
            raise
        _note(primary, exc)


def managed_directory(root, *parts, create=False):
    for part in parts:
        root = root / part
        _ordinary(root, {"directory"})
        if create:
            fs.mkdir(root, exist_ok=True)
    return root


def open_operation_log(root, name):
    path = managed_directory(root, "logs") / name
    _ordinary(path, {"file"})

    def append(file):
        def opener(name, flags):
            return os.open(name, flags | getattr(os, "O_NOFOLLOW", 0), 0o600)
        if os.name == "nt":
            handle = fs.open_file(file, "a", encoding="utf-8")
        else:
            handle = open(file, "a", encoding="utf-8", opener=opener)
        try:
            info = os.fstat(handle.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("The operation log must be an ordinary workspace file without links.")
            return handle
        except BaseException:
            handle.close()
            raise

    return fs.call("open the workspace operation log", append, path)


def replace_metadata(path, data):
    temporary = path.with_name(".m-" + uuid.uuid4().hex)
    created = False
    try:
        def write(file):
            nonlocal created
            # Open exclusively before writing, so even the staging path cannot
            # overwrite another file through an existing link.
            with fs.open_file(file, "x", encoding="utf-8") as handle:
                created = True
                handle.buffer.write(data)
        fs.call("stage workspace metadata", write, temporary)
        fs.call("replace workspace metadata", os.replace, temporary, path)
    except BaseException as exc:
        if created:
            _cleanup(lambda: fs.call("clean up staged metadata", lambda p: p.unlink(missing_ok=True), temporary), exc)
        raise


def _write_json(path, data):
    def write(file):
        with fs.open_file(file, "x", encoding="utf-8") as handle:
            handle.write(json.dumps(data, indent=2) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
    fs.call("write a recovery manifest", write, path)


def _read_json(path):
    def read(file):
        with fs.open_file(file, "r", encoding="utf-8") as handle:
            return handle.read()
    return json.loads(fs.call("read a recovery manifest", read, path))


def _bundled_launcher_bytes():
    return Path(__file__).with_name("launcher.py").read_bytes()


def _active_launcher_needs_migration(root, installation, *, restoring=False):
    from scpy_installer.core import launcher_upgrade

    # Bare environments without installed shortcuts do not use start.py.
    if "profile" not in installation:
        return False
    path = root / "start.py"
    if _component(root, "start.py") is None:
        if restoring:
            return False
        raise ValueError("The workspace launcher is missing. Restore the workspace before updating software.")
    original = fs.call("read the installed launcher", fs.read_bytes, path)
    current = _bundled_launcher_bytes()
    if original.replace(b"\r\n", b"\n") == current.replace(b"\r\n", b"\n"):
        return False
    if launcher_upgrade(original, current):
        return True
    raise ValueError(
        "The workspace launcher (start.py) is customized or unrecognized. It was left unchanged. "
        "Contact support to apply the startup guard before changing software."
    )


def _prepare_guarded_launcher(root, installation, emit):
    if "profile" not in installation:
        return False
    path = root / "start.py"
    exists = _component(root, "start.py") is not None
    original = fs.call("read the prepared launcher", fs.read_bytes, path) if exists else b""
    current = _bundled_launcher_bytes()
    if original.replace(b"\r\n", b"\n") != current.replace(b"\r\n", b"\n"):
        # The old bytes were verified against the manifest and remain in
        # the snapshot. Activate the current protection with the software.
        replace_metadata(path, current)
        if fs.call("verify the prepared launcher", fs.read_bytes, path) != current:
            raise ValueError("Prepared workspace launcher failed integrity verification.")
        emit("The guarded launcher will be kept when restoring the previous software.")
    return True


def create_snapshot(root, label, *, emit=print, lock=None):
    root = Path(root).expanduser().resolve()
    if lock is not None:
        return _create_snapshot(root, label, emit)
    lock = take_lock(root)
    primary = None
    try:
        return _create_snapshot(root, label, emit)
    except BaseException as exc:
        primary = exc
        raise
    finally:
        release_lock(lock, primary)


def _create_snapshot(root, label, emit):
    root, installation = read_installation(root)
    if installation.get("status") != "ready":
        raise ValueError("Choose a ready workspace")
    from scpy_installer.core import ensure_desktop_launcher
    from scpy_installer.restart import running_servers, wait_for_workspace_python

    if _active_launcher_needs_migration(root, installation):
        # Updates from Home can precede the first Desktop launch. Keep the
        # operation lock across migration and check for a racing old launcher.
        if running_servers(root):
            raise ValueError("Stop JupyterLab before updating software")
        wait_for_workspace_python(root)
        ensure_desktop_launcher(root)
        if running_servers(root):
            raise ValueError("Stop JupyterLab before updating software")
        emit("Updated the workspace launcher and kept a backup of the previous version.")
    wait_for_workspace_python(root)
    store = _store(root)
    components = _components(root)
    if not {"env", MARKER} <= set(components):
        raise ValueError("The installed Python environment is missing. Choose a ready workspace.")
    _capacity(root, _inventory(root, components, hashes=False)[2])
    identifier = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]
    work = store / (".p-" + identifier[-8:])
    fs.mkdir(work)
    try:
        emit("Saving a verified software restore point before updating...")
        expected = _inventory(root, components)
        for name in components:
            _copy(root / name, work / "software" / name, name)
        files, directories, size = _inventory(work / "software", components)
        if _components(root) != components or _inventory(root, components) != expected:
            raise RuntimeError("Software changed while the restore point was being copied")
        if (files, directories, size) != expected:
            raise ValueError("Restore point copy failed integrity verification.")
        manifest = {"kind": KIND, "id": identifier, "workspace_id": installation["id"], "root": str(root), "label": label,
                    "created": datetime.now(UTC).isoformat(), "components": components, "files": files, "directories": directories}
        _write_json(work / "snapshot.json", manifest)
        if _read_json(work / "snapshot.json") != manifest:
            raise ValueError("Restore point manifest failed integrity verification.")
        fs.rename(work, store / identifier)
    except BaseException as exc:
        _cleanup(lambda: fs.remove_tree(work), exc)
        raise
    emit(f"Restore point ready: {identifier}. Notebooks and data are excluded.")
    return identifier


def _manifest(directory, root, workspace_id):
    path = directory / "snapshot.json"
    if _ordinary(directory, {"directory"}) is None or _ordinary(path, {"file"}) is None:
        raise ValueError("Restore point is incomplete. Choose another restore point.")
    data = _read_json(path)
    if (
        not isinstance(data, dict) or data.get("kind") != KIND or data.get("id") != directory.name
        or data.get("root") != str(root) or data.get("workspace_id") != workspace_id
        or not isinstance(data.get("label"), str) or not isinstance(data.get("created"), str)
        or not isinstance(data.get("components"), list)
        or any(not isinstance(name, str) or name not in COMPONENTS for name in data["components"])
        or len(set(data["components"])) != len(data["components"])
        or not {"env", MARKER} <= set(data["components"]) or not isinstance(data.get("files"), dict)
        or ("directories" in data and not isinstance(data["directories"], list))
    ):
        raise ValueError("Restore point manifest is invalid or belongs to a different workspace.")
    return data


def list_snapshots(root):
    root, installation = read_installation(root)
    result = []
    for directory in fs.children(_store(root)):
        if not IDENTIFIER.fullmatch(directory.name):
            continue
        try:
            data = _manifest(directory, root, installation["id"])
        except (OSError, ValueError):
            continue
        result.append({key: data[key] for key in ("id", "label", "created")})
    return sorted(result, key=lambda item: item["created"], reverse=True)


def _verify_tree(software, snapshot):
    if _ordinary(software, {"directory"}) is None:
        raise ValueError("Restore point is incomplete. Choose another restore point.")
    files, directories, size = _inventory(software, snapshot["components"])
    # All entries must belong to a component or be a structural parent of one.
    def check(directory):
        for path in fs.children(directory):
            key = path.relative_to(software).as_posix()
            if key in snapshot["components"]:
                continue
            if not any(name.startswith(key + "/") for name in snapshot["components"]):
                raise ValueError("Restore point contains unexpected entries.")
            if _ordinary(path, {"directory"}) is None:
                raise ValueError("Restore point is incomplete.")
            check(path)
    check(software)
    if files != snapshot["files"] or ("directories" in snapshot and directories != snapshot["directories"]):
        raise ValueError("Restore point failed integrity verification; choose another restore point.")
    marker = _read_json(software / MARKER)
    if (not isinstance(marker, dict) or marker.get("kind") != INSTALLATION_KIND
            or marker.get("root") != snapshot["root"]
            or marker.get("id") != snapshot["workspace_id"] or marker.get("status") != "ready"):
        raise ValueError("Restore point contains an invalid workspace record.")
    return directories, size


def check_recovery(root):
    if _ordinary(root / LOCK, {"directory"}) is not None and fs.entry(root / LOCK / JOURNAL)[0] is not None:
        raise RecoveryRequired(RECOVERY_REQUIRED)


def take_lock(root):
    lock = root / LOCK
    check_recovery(root)
    try:
        fs.mkdir(lock)
    except fs.FilesystemError as exc:
        if isinstance(exc.__cause__, FileExistsError):
            raise WorkspaceOperationBusy(
                "Another workspace operation is already running. If it was interrupted, "
                "keep the backups and contact support before removing the operation lock."
            ) from None
        raise
    return lock


def begin_recovery(lock, identifier, operation, *, staging=None):
    journal = lock / JOURNAL
    state = {"snapshot": identifier, "operation": operation, "staging": staging}
    if fs.entry(journal)[0] is None:
        _write_json(journal, state)
        return
    # Keep the update's recovery record intact until the rollback staging
    # directory can be identified in a replacement record.
    pending = lock / "recovery.new"
    try:
        _write_json(pending, state)
        fs.call("record the restore staging directory", os.replace, pending, journal)
    except BaseException as exc:
        _cleanup(lambda: fs.call("clean up the journal staging file", lambda p: p.unlink(missing_ok=True), pending), exc)
        raise


def finish_recovery(lock):
    fs.call("complete the recovery transaction", Path.unlink, lock / JOURNAL)


def release_lock(lock, primary=None):
    def release():
        if fs.entry(lock / JOURNAL)[0] is None:
            fs.call("release the workspace operation lock", Path.rmdir, lock)
    _cleanup(release, primary)


def _verify_restored(root, emit, uv):
    from scpy_installer.core import CommandRunner, uv_binary
    from scpy_installer.launcher import python_path, workspace_environment

    python = python_path(root)
    runner = CommandRunner(root, emit=emit)
    env = workspace_environment(root)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    runner.run_command([uv or uv_binary(), "--no-config", "--offline", "pip", "check", "--python", python], env)
    smoke = """
import json
import sys
from importlib.metadata import entry_points
from importlib.util import find_spec
from pathlib import Path

import ipykernel
import jupyter_server
import jupyterlab
import spectrochempy as scp

for plugin in entry_points(group="spectrochempy.plugins"):
    plugin.load()
    if plugin.name == "nmr":
        import nmrglue
        if scp.nmr is None:
            raise RuntimeError("The restored NMR plugin has no namespace")

if find_spec("scpy_installer_save_bridge") is not None:
    import scpy_installer_save_bridge
    extension, server_config = map(Path, sys.argv[1:])
    if json.loads(extension.read_text(encoding="utf-8"))["name"] != "scpy-installer-save-bridge":
        raise RuntimeError("The restored JupyterLab bridge extension is invalid")
    if not json.loads(server_config.read_text(encoding="utf-8"))["ServerApp"]["jpserver_extensions"]["scpy_installer_save_bridge"]:
        raise RuntimeError("The restored Jupyter Server bridge configuration is invalid")
"""
    bridge_paths = (
        root / "env/share/jupyter/labextensions/scpy-installer-save-bridge/package.json",
        root / "env/etc/jupyter/jupyter_server_config.d/scpy-installer-save-bridge.json",
    )
    runner.run_command([python, "-c", smoke, *map(fs.native_path, bridge_paths)], env, capture=True)


def _undo_replacements(root, transaction, attempted, current, components):
    for name in reversed(attempted):
        target = _component(root, name)
        old = _component(transaction / "c", name)
        prepared = _component(transaction / "p", name)
        if name in current and old is None:
            if target is None:
                raise RuntimeError("The previous software entry is missing during rollback")
            # The first rename did not take place.
            continue
        if target is not None:
            if name not in components or prepared is not None:
                raise RuntimeError("Software replacement state is ambiguous")
            fs.rename(target, transaction / "p" / name)
        if old is not None:
            fs.rename(old, root / name)


def _remove_restore_staging(transaction, primary):
    try:
        fs.remove_tree(transaction)
    except BaseException as exc:  # noqa: BLE001 - restoration has already ended
        if primary is not None:
            _note(primary, exc)
        else:
            with suppress(OSError):
                print("Software was restored. Recovery staging cleanup could not finish.", file=sys.stderr)
                if isinstance(exc, fs.FilesystemError):
                    print(exc.diagnostic(), file=sys.stderr)


def report_progress(emit, message):
    try:
        emit(message)
    except BaseException:  # noqa: BLE001 - progress must not stop or invalidate a restore
        with suppress(Exception, KeyboardInterrupt):
            print("The workspace operation could not report progress.", file=sys.stderr)


def restore_snapshot(root, identifier, *, emit=print, verify=None, lock=None, uv=None):
    from scpy_installer.core import ensure_desktop_launcher
    from scpy_installer.restart import running_servers, wait_for_workspace_python

    def progress(message):
        report_progress(emit, message)

    root = Path(root).expanduser().resolve()
    owns_lock = lock is None
    lock = take_lock(root) if owns_lock else lock
    transaction = None
    primary = None
    preserve = False
    journal_started = False
    attempted = []
    committed = False
    keep_replaced = False
    try:
        root, installation = read_installation(root)
        migrate_launcher = _active_launcher_needs_migration(root, installation, restoring=True)
        if running_servers(root):
            raise ValueError("Stop JupyterLab before restoring software")
        wait_for_workspace_python(root)
        if not isinstance(identifier, str) or not IDENTIFIER.fullmatch(identifier):
            raise ValueError("Choose a known restore point")
        directory = _store(root) / identifier
        snapshot = _manifest(directory, root, installation["id"])
        directories, size = _verify_tree(directory / "software", snapshot)
        _capacity(root, size)
        current = _components(root)
        try:
            _inventory(root, current, hashes=False)
        except (OSError, ValueError, RuntimeError):
            # Installation may have stopped mid-replacement. Only rename
            # its checked top-level entries and leave the old tree intact.
            keep_replaced = True
        staging = _store(root) / (".r-" + uuid.uuid4().hex[:8])
        fs.mkdir(staging)
        transaction = staging
        progress("Preparing the previous software environment; notebooks and data are kept...")
        for name in snapshot["components"]:
            _copy(directory / "software" / name, transaction / "p" / name, name)
        if _verify_tree(transaction / "p", snapshot)[0] != directories:
            raise ValueError("Prepared restore point failed integrity verification.")
        prepared_components = set(snapshot["components"])
        if _prepare_guarded_launcher(transaction / "p", installation, progress):
            prepared_components.add("start.py")
        begin_recovery(lock, identifier, "restore" if owns_lock else "update rollback", staging=transaction.name)
        journal_started = True
        if migrate_launcher:
            # Upgrade the recognized legacy shortcut offline, after validating
            # the saved software. Close the interval where an old launcher
            # could have started while the restore point was being prepared.
            ensure_desktop_launcher(root)
            if running_servers(root):
                raise ValueError("Stop JupyterLab before restoring software")
            wait_for_workspace_python(root)
        for name in COMPONENTS:
            target = root / name
            old = transaction / "c" / name
            attempted.append(name)
            if name in current:
                fs.mkdir(old.parent, parents=True, exist_ok=True)
                fs.rename(target, old)
            if name in prepared_components:
                fs.mkdir(target.parent, parents=True, exist_ok=True)
                fs.rename(transaction / "p" / name, target)
        if verify:
            verify(root)
        else:
            _verify_restored(root, progress, uv)
        committed = True
        if journal_started:
            finish_recovery(lock)
    except BaseException as exc:
        primary = exc
        try:
            if attempted and not committed:
                _undo_replacements(root, transaction, attempted, current, prepared_components)
            if journal_started and not committed and owns_lock:
                finish_recovery(lock)
        except BaseException as rollback:  # noqa: BLE001 - preserve recovery files on interruption
            preserve = True
            failure = RecoveryRequired(RECOVERY_REQUIRED)
            _note(failure, rollback)
            primary = failure
            raise failure from exc
        if committed:
            preserve = True
            primary = RecoveryRequired(RECOVERY_REQUIRED)
            raise primary from exc
        raise
    finally:
        try:
            if transaction and not preserve and not (committed and keep_replaced):
                _remove_restore_staging(transaction, primary)
        finally:
            if owns_lock:
                release_lock(lock, primary)
    if keep_replaced:
        progress("The previous software is active. The damaged software was retained in the backups folder.")
    progress("Previous software restored. Notebooks, data and account settings were kept.")
