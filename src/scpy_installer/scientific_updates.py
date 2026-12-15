"""Traceable scientific channels, startup checks and reversible batch updates."""

import hashlib
import json
import re
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from email.parser import Parser
from pathlib import Path
from urllib.request import Request, urlopen

from scpy_installer.https import https_context
from scpy_installer.core import MARKER, CommandRunner, read_installation, uv_binary
from scpy_installer.launcher import python_path, workspace_environment
from scpy_installer.management import _environment, inspect_extensions, normalize
from scpy_installer.plugins import OFFICIAL
from scpy_installer.private_git import ensure_git

CORE_REPO = "https://github.com/spectrochempy/spectrochempy.git"
SOURCES = {
    "spectrochempy": {
        "title": "SpectroChemPy",
        "repository": CORE_REPO,
        "subdirectory": "",
        "namespace": None,
    },
    **{
        info["package"]: {
            "title": info["title"],
            "repository": "https://github.com/spectrochempy/spectrochempy_nmr.git"
            if name == "nmr"
            else CORE_REPO,
            "subdirectory": "" if name == "nmr" else "plugins/" + info["package"],
            "namespace": name,
        }
        for name, info in OFFICIAL.items()
    },
}
CHANNELS = ("stable", "rc", "latest", "pinned")


def _json(url):
    request = Request(
        url, headers={"User-Agent": "SpectroChemPy-Assistant", "Accept": "application/json"}
    )
    with urlopen(request, timeout=12, context=https_context()) as response:
        return json.load(response)


def published_version(package, channel):
    from packaging.version import InvalidVersion, Version

    data = _json(f"https://pypi.org/pypi/{package}/json")
    candidates = []
    for value, files in data["releases"].items():
        try:
            version = Version(value)
        except InvalidVersion:
            continue
        if not any(not file.get("yanked", False) for file in files):
            continue
        if channel == "stable" and not version.is_prerelease and not version.is_devrelease:
            candidates.append(version)
        if channel == "rc" and version.pre and version.pre[0] == "rc" and not version.is_devrelease:
            candidates.append(version)
    if not candidates:
        raise ValueError(f"No {channel.upper()} release is published for {package}")
    return str(max(candidates))


def master_revision(repository):
    slug = repository.removeprefix("https://github.com/").removesuffix(".git")
    revision = _json(f"https://api.github.com/repos/{slug}/commits/master")["sha"]
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("The official master branch did not resolve to a commit")
    return revision


def policies(manifest):
    saved = manifest.get("scientific_channels", {})
    result = {name: dict(value) for name, value in saved.items() if name in SOURCES}
    source = manifest.get("spectrochempy_source", {})
    if (
        "spectrochempy" not in result
        and source.get("kind") == "github"
        and source.get("requested_ref") == "master"
    ):
        result["spectrochempy"] = {
            "channel": "latest",
            "revision": source.get("resolved_revision"),
            "version": source.get("version"),
        }
    return result


def manifest_revision(manifest):
    return hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def check_updates(root, selections=None, *, inventory=None, emit=lambda text: None):
    from packaging.version import Version

    root, manifest = read_installation(root)
    inventory = inventory or inspect_extensions(root, emit=emit)
    installed = {normalize(item["name"]): item["version"] for item in inventory["packages"]}
    saved = policies(manifest)
    non_pypi = {
        normalize(item["id"]) for item in inventory["plugins"] if item.get("source") != "PyPI"
    }
    if manifest.get("spectrochempy_source", {}).get("kind") in {"github", "development"}:
        non_pypi.add("spectrochempy")
    choices = (
        selections
        if selections is not None
        else {name: saved.get(name, {"channel": "stable"}) for name in SOURCES if name in installed}
    )
    unknown = set(choices) - set(SOURCES)
    if unknown:
        raise ValueError("Choose official scientific components")
    revisions = {}
    revision_lock = Lock()

    def lookup(name):
        selection = choices[name]
        channel = selection.get("channel")
        if channel not in CHANNELS:
            raise ValueError("Choose stable, rc, latest or pinned")
        row = {
            "package": name,
            "title": SOURCES[name]["title"],
            "installed": installed.get(name),
            "channel": channel,
            "installed_revision": saved.get(name, {}).get("revision"),
            "source_change": name in non_pypi and channel != "latest",
        }
        try:
            if channel == "latest":
                repository = SOURCES[name]["repository"]
                with revision_lock:
                    if repository not in revisions:
                        try:
                            revisions[repository] = master_revision(repository)
                        except Exception as exc:
                            revisions[repository] = exc
                if isinstance(revisions[repository], Exception):
                    raise revisions[repository]
                row["revision"] = revisions[repository]
                row["available"] = "master @ " + row["revision"][:10]
                row["needs_update"] = row["installed_revision"] != row["revision"]
                row["newer_available"] = row["needs_update"]
            else:
                value = (
                    selection.get("version")
                    if channel == "pinned"
                    else published_version(name, channel)
                )
                if not value:
                    raise ValueError("Enter an exact pinned version")
                Version(value)
                row["version"] = value
                row["newer_available"] = not row["source_change"] and (
                    not row["installed"] or Version(value) > Version(row["installed"])
                )
                row["available"] = value
                row["needs_update"] = (
                    not row["installed"]
                    or Version(row["installed"]) != Version(value)
                    or name in non_pypi
                )
            row["status"] = "Update available" if row["needs_update"] else "Up to date"
        except Exception as exc:
            row.update(status=f"Check unavailable: {exc}", needs_update=False, error=str(exc))
        return row

    # Keep one lookup per repository and avoid unbounded startup work.
    for name in choices:
        emit(f"Checking {name} ({choices[name].get('channel')})...")
    with ThreadPoolExecutor(max_workers=4) as pool:
        result = list(pool.map(lookup, choices))
    return {
        "components": result,
        "workspace_revision": manifest_revision(manifest),
        "requested": selections or {},
        "auto_update_latest": manifest.get("auto_update_latest", True),
    }


def startup_selection(status):
    if not status.get("auto_update_latest", True):
        return {}
    return {
        row["package"]: {"channel": "latest"}
        for row in status["components"]
        if row["channel"] == "latest" and row.get("needs_update") and not row.get("error")
    }


def workspace_summary(inventory, server, status=None):
    packages = {normalize(item["name"]): item["version"] for item in inventory["packages"]}
    rows = {row["package"]: row for row in (status or {}).get("components", [])}

    def describe(name, title):
        text = f"{title} {packages.get(name, '?')}"
        row = rows.get(name)
        if row:
            text += f" [{row['channel']}]"
            if row.get("installed_revision"):
                text += " @ " + row["installed_revision"][:10]
            if row.get("error"):
                text += " — update check unavailable"
            elif row.get("needs_update"):
                text += " → " + row["available"]
        return text

    lines = [
        describe("spectrochempy", "SpectroChemPy")
        + f" | JupyterLab {packages.get('jupyterlab', '?')}"
    ]
    lines.extend(describe(normalize(item["id"]), item["name"]) for item in inventory["plugins"])
    lines.append(f"{len(inventory['connectors'])} AI connector(s) | JupyterLab {server}")
    return "\n".join(lines)


def _managed_paths(root):
    for name in (
        "env",
        "cache",
        "checks",
        "logs",
        MARKER,
        "SOURCE.json",
        "requirements-installed.txt",
    ):
        path = root / name
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError("Scientific software paths must stay inside the managed workspace")


def _build(root, name, revision, uv, runner, env, downloaded):
    from scpy_installer.recovery import managed_directory

    info = SOURCES[name]
    repository = info["repository"]
    git = ensure_git(root, env, runner)
    if repository not in downloaded:
        key = hashlib.sha256(repository.encode()).hexdigest()[:12]
        directory = managed_directory(root, "cache", "scientific-sources", create=True) / key
        if directory.is_symlink() or not directory.resolve().is_relative_to(root):
            raise ValueError("Scientific source cache must stay inside this workspace")
        if (directory / ".git").exists() and (
            (directory / ".git").is_symlink() or not (directory / ".git").is_dir()
        ):
            raise ValueError("Scientific source cache is not a managed checkout")
        git_env = dict(env, GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1")
        if not (directory / ".git").exists():
            runner.run_command([git, "init", "--quiet", directory], git_env)
            runner.run_command(
                [git, "-C", directory, "remote", "add", "origin", repository], git_env
            )
        runner.run_command(
            [
                git,
                "-C",
                directory,
                "fetch",
                "--filter=blob:none",
                "--tags",
                "--no-recurse-submodules",
                "origin",
                revision,
            ],
            git_env,
        )
        runner.run_command([git, "-C", directory, "checkout", "--detach", revision], git_env)
        actual = runner.run_command(
            [git, "-C", directory, "rev-parse", "HEAD"], git_env, capture=True
        ).strip()
        if actual != revision:
            raise RuntimeError("The scientific source revision changed before building")
        downloaded[repository] = directory
    source = downloaded[repository] / info["subdirectory"]
    if not source.resolve().is_relative_to(downloaded[repository].resolve()):
        raise ValueError("Scientific source directory is outside its checkout")
    output = managed_directory(root, "checks", "scientific-wheels", create=True) / uuid.uuid4().hex
    output.mkdir()
    runner.run_command(
        [
            uv,
            "--no-config",
            "build",
            "--wheel",
            "--python",
            python_path(root),
            "--out-dir",
            output,
            source,
        ],
        env,
    )
    wheels = list(output.glob("*.whl"))
    if len(wheels) != 1:
        raise RuntimeError("Expected one scientific wheel")
    wheel = wheels[0]
    with zipfile.ZipFile(wheel) as archive:
        entries = [path for path in archive.namelist() if path.endswith(".dist-info/METADATA")]
        if len(entries) != 1:
            raise RuntimeError("Invalid scientific wheel")
        metadata = Parser().parsestr(archive.read(entries[0]).decode("utf-8"))
        if normalize(metadata["Name"]) != name:
            raise RuntimeError("Scientific wheel has an unexpected package name")
    return wheel, {
        "channel": "latest",
        "revision": revision,
        "repository": repository,
        "subdirectory": info["subdirectory"],
        "version": metadata["Version"],
        "sha256": hashlib.sha256(wheel.read_bytes()).hexdigest(),
    }


def update_scientific(root, selections, *, auto_update_latest=True, expected=None, uv=None, emit=print):
    from scpy_installer import recovery_fs as fs
    from scpy_installer.recovery import (
        RECOVERY_REQUIRED,
        RecoveryRequired,
        _cleanup,
        _note,
        begin_recovery,
        check_recovery,
        create_snapshot,
        finish_recovery,
        managed_directory,
        open_operation_log,
        release_lock,
        replace_metadata,
        restore_snapshot,
        take_lock,
    )
    from scpy_installer.restart import running_servers, wait_for_workspace_python

    check_recovery(Path(root).expanduser().resolve())
    root, manifest = read_installation(root)
    _managed_paths(root)
    if manifest.get("status") != "ready":
        raise ValueError("Choose a ready workspace")
    if running_servers(root):
        raise ValueError("Close JupyterLab before updating scientific software")
    if not selections or set(selections) - set(SOURCES):
        raise ValueError("Select official scientific components")
    lock = take_lock(root)
    snapshot = None
    primary = None
    mutated = False
    metadata_started = False
    metadata_before = {}
    try:
        # A notification can remain pending through confirmation/save dialogs.
        # Re-read after acquiring the same lock used by other software managers.
        root, manifest = read_installation(root)
        if running_servers(root):
            raise ValueError("Close JupyterLab before updating scientific software")
        if expected is not None:
            if not isinstance(expected, dict) or expected.get("workspace_revision") != manifest_revision(manifest):
                raise ValueError("Workspace configuration changed. Check Updates again before installing.")
            if not isinstance(expected.get("components"), dict) or set(expected["components"]) != set(selections):
                raise ValueError("Check Updates again before installing these components.")
        metadata_before = {
            name: fs.call("read workspace metadata", fs.read_bytes, root / name)
            if fs.entry(root / name)[0] is not None else None
            for name in (MARKER, "SOURCE.json", "requirements-installed.txt")
        }
        executable = Path(uv) if uv else uv_binary()
        env = _environment(root)
        with open_operation_log(root, "scientific-updates.log") as log:
            runner = CommandRunner(root, emit=emit, log=log)
            inventory = inspect_extensions(root, emit=emit, lock=lock)
            status = check_updates(root, selections, inventory=inventory, emit=emit)
            if expected is not None:
                for row in status["components"]:
                    identity = {key: row.get(key) for key in ("installed", "channel", "available", "revision")}
                    if (identity != expected["components"].get(row["package"])
                            or row.get("source_change") or not row.get("newer_available") or row.get("error")):
                        raise ValueError("Workspace software or available versions changed. Check Updates again before installing.")
            failures = [row for row in status["components"] if row.get("error")]
            if failures:
                raise ValueError("; ".join(row["title"] + ": " + row["error"] for row in failures))
            records = policies(manifest)
            requests, downloaded = [], {}
            changed_names = {row["package"] for row in status["components"] if row["needs_update"]}
            for row in status["components"]:
                name = row["package"]
                if not row["needs_update"]:
                    records[name] = {
                        **(records.get(name, {}) if row["channel"] == "latest" else {}),
                        "channel": row["channel"],
                        "version": row.get("version") or row["installed"],
                    }
                    continue
                if row["channel"] == "latest":
                    wheel, record = _build(
                        root, name, row["revision"], executable, runner, env, downloaded
                    )
                    requests.append(str(wheel))
                    records[name] = record
                else:
                    requests.append(name + "==" + row["version"])
                    records[name] = {"channel": row["channel"], "version": row["version"]}
            if requests:
                # Explicitly selected scientific packages may move together. Never upgrade
                # the core or another plugin merely to satisfy a plugin-only request.
                protected = {normalize(item["id"]) for item in inventory["plugins"]} | {
                    "spectrochempy",
                    "jupyterlab",
                    "ipykernel",
                    "nbformat",
                    "nbclient",
                    "jupyter-ai",
                }
                constraints = managed_directory(root, "checks") / "scientific-constraints.txt"
                replace_metadata(
                    constraints, "".join(
                        f"{item['name']}=={item['version']}\n"
                        for item in inventory["packages"]
                        if normalize(item["name"]) in protected - changed_names
                    ).encode(),
                )
                command = [
                    executable,
                    "--no-config",
                    "pip",
                    "install",
                    "--python",
                    python_path(root),
                    "--constraint",
                    constraints,
                ]
                for name in changed_names:
                    command.extend(["--upgrade-package", name, "--reinstall-package", name])
                command.extend(requests)
                runner.run_command([*command, "--dry-run"], env)
                snapshot = create_snapshot(root, "Before scientific channel update", emit=emit, lock=lock)
                wait_for_workspace_python(root)
                begin_recovery(lock, snapshot, "scientific update")
                mutated = True
                runner.run_command(command, env)
                runner.run_command(
                    [executable, "--no-config", "pip", "check", "--python", python_path(root)], env
                )
                installed_plugins = {normalize(item["id"]) for item in inventory["plugins"]}
                namespaces = [
                    SOURCES[name]["namespace"]
                    for name in set(selections) | installed_plugins
                    if name in SOURCES and SOURCES[name]["namespace"]
                ]
                runner.run_command(
                    [
                        python_path(root),
                        "-c",
                        "import spectrochempy as scp; "
                        + "; ".join(f"getattr(scp, {value!r})" for value in namespaces),
                    ],
                    workspace_environment(root, base=env),
                )
            actual = inspect_extensions(root, emit=emit, lock=lock)
            plugin_names = {normalize(item["id"]) for item in actual["plugins"]}
            if any(name != "spectrochempy" and name not in plugin_names for name in selections):
                raise RuntimeError("An updated package no longer declares a scientific plugin")
            versions = {normalize(item["name"]): item["version"] for item in actual["packages"]}
            for name in selections:
                if name not in versions:
                    raise RuntimeError(f"Updated component is missing: {name}")
                records[name]["version"] = versions[name]
            freeze = runner.run_command(
                [
                    executable,
                    "--no-config",
                    "--quiet",
                    "pip",
                    "freeze",
                    "--python",
                    python_path(root),
                ],
                env,
                capture=True,
            )
            metadata_started = True
            manifest["scientific_channels"] = records
            manifest["auto_update_latest"] = bool(auto_update_latest)
            manifest["scientific_plugins"] = [
                {"package": item["id"], **item} for item in actual["plugins"]
            ]
            if "spectrochempy" in selections:
                record = records["spectrochempy"]
                manifest["spectrochempy_source"] = {
                    "kind": "github" if record["channel"] == "latest" else "published",
                    **record,
                }
                replace_metadata(root / "SOURCE.json", (json.dumps(manifest["spectrochempy_source"], indent=2) + "\n").encode())
            replace_metadata(root / MARKER, (json.dumps(manifest, indent=2) + "\n").encode())
            replace_metadata(root / "requirements-installed.txt", freeze.encode())
        if mutated:
            finish_recovery(lock)
        return actual
    except BaseException as exc:
        primary = exc
        if mutated:
            try:
                restore_snapshot(root, snapshot, emit=emit, lock=lock, uv=executable)
            except BaseException as rollback:  # noqa: BLE001 - retain the journal on interruption
                failure = RecoveryRequired(RECOVERY_REQUIRED)
                _note(failure, rollback)
                primary = failure
                raise failure from exc
        elif metadata_started:
            for name, value in metadata_before.items():
                path = root / name
                if value is None:
                    _cleanup(lambda path=path: path.unlink(missing_ok=True), exc)
                else:
                    _cleanup(lambda path=path, value=value: replace_metadata(path, value), exc)
        raise
    finally:
        release_lock(lock, primary)


def save_automatic_updates(root, enabled):
    from scpy_installer.recovery import release_lock, replace_metadata, take_lock

    root, _ = read_installation(root)
    _managed_paths(root)

    lock = take_lock(root)
    primary = None
    try:
        _, manifest = read_installation(root)
        manifest["auto_update_latest"] = bool(enabled)
        replace_metadata(root / MARKER, (json.dumps(manifest, indent=2) + "\n").encode())
    except BaseException as exc:
        primary = exc
        raise
    finally:
        release_lock(lock, primary)
