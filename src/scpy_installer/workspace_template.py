"""Reinstall a workspace configuration, never clone its environment or studies."""

import hashlib
import json
import os
import re
from pathlib import Path

from packaging.version import Version

from scpy_installer import core, preferences, scientific_updates
from scpy_installer.management import inspect_extensions, normalize
from scpy_installer.plugins import external_plugin, install_plugins
from scpy_installer.versions import validate_selection

def inspect_configuration(root, *, emit=lambda text: None):
    root, manifest = core.read_installation(Path(root))
    if manifest.get("status") != "ready":
        raise ValueError("Choose a ready source workspace")
    inventory = inspect_extensions(root, emit=emit)
    installed = {normalize(row["name"]): row["version"] for row in inventory["packages"]}
    policy = scientific_updates.policies(manifest)
    core_version = installed.get("spectrochempy")
    if not core_version:
        raise ValueError("The source workspace has no installed SpectroChemPy")
    Version(core_version)
    source = manifest.get("spectrochempy_source", {})
    if not isinstance(source, dict):
        raise ValueError("The recorded SpectroChemPy source is unrecognized")
    if "spectrochempy" not in policy and str(source.get("requirement", "")).startswith("spectrochempy=="):
        version = source["requirement"].split("==", 1)[1]
        Version(version)
        policy["spectrochempy"] = {"channel": "pinned", "version": version}
    channel = policy.get("spectrochempy", {}).get("channel", "stable")
    kwargs = {}
    errors = []
    scientific = {}
    # Missing metadata is supported only for legacy installations; an explicit
    # unidentified source must never silently become a published installation.
    if source and source.get("kind") not in ("development", "github", "published"):
        errors.append("The recorded SpectroChemPy source is unrecognized. Repair it or create with defaults instead.")
    elif source.get("kind") == "development":
        raw_path = source.get("source")
        try:
            if not isinstance(raw_path, str) or not raw_path.strip() or not Path(raw_path).is_absolute():
                raise ValueError()
            kwargs["scp_source"] = str(validate_selection(source=raw_path))
        except (ValueError, OSError):
            errors.append("The local SpectroChemPy source folder is unavailable or invalid.")
    elif source.get("kind") == "github" and channel != "latest":
        kwargs["scp_github"] = source.get("requested_ref") or source.get("resolved_revision")
        if not kwargs["scp_github"]:
            errors.append("The original GitHub source cannot be identified.")
    else:
        scientific["spectrochempy"] = policy.get("spectrochempy", {"channel": "stable"})
        if channel == "pinned":
            kwargs["scp_version"] = policy["spectrochempy"].get("version") or core_version
        elif channel in {"latest", "rc"}:
            kwargs["scp_channel"] = channel
    source_label = f"GitHub ref {kwargs['scp_github']}" if kwargs.get("scp_github") else f"Local source: {kwargs['scp_source']}" if kwargs.get("scp_source") else channel
    summary = [f"SpectroChemPy {core_version} · {source.get('kind', 'published')} · {source_label}"]
    external = []
    for item in inventory["plugins"]:
        name = normalize(item["id"])
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", name):
            raise ValueError("Unrecognized plugin distribution name")
        Version(item["version"])
        choice = policy.get(name, {"channel": "stable"})
        summary.append(f"{name} {item['version']} · {choice['channel']} · {item['source']}")
        if choice["channel"] == "latest" and item["source"] == "project":
            errors.append(f"Review the conflicting local-project source and Latest policy for {name} before reusing this configuration.")
        elif choice["channel"] == "latest" and name in scientific_updates.SOURCES:
            scientific[name] = choice
        elif item["source"] == "PyPI" and name in scientific_updates.SOURCES:
            scientific[name] = choice
        elif item["source"] == "PyPI":
            external.append(f"{name}=={item['version']}")
        elif item["source"] in {"project", "wheel"}:
            try:
                spec, distribution = external_plugin(item.get("path", ""))
                if normalize(distribution) != name or not Path(spec).exists():
                    raise ValueError()
                external.append(spec)
            except (ValueError, OSError):
                errors.append(f"Choose an accessible wheel/project for {name}, or create with defaults instead.")
        else:
            errors.append(f"The source of {name} is not reproducible from its recorded metadata. Create with defaults or repair its source first.")
    pref = preferences.read_preferences(root)
    selected_pref = {key: pref[key] for key in ("datadir", "csv_delimiter")}
    data_folder = Path(pref["datadir"])
    if not data_folder.is_dir() or not os.access(data_folder, os.R_OK | os.X_OK):
        errors.append("The referenced data folder is unavailable. Reconnect it or create with defaults instead.")
    summary += [f"Data folder reference: {pref['datadir']} (files are not copied)", f"CSV separator: {pref['csv_delimiter']!r}"]
    summary.append("Channels are resolved again in the new environment; this is not a byte-for-byte environment clone.")
    evidence = {"manifest": manifest, "plugins": sorted(inventory["plugins"], key=lambda row: normalize(row["id"])), "packages": sorted(inventory["packages"], key=lambda row: normalize(row["name"])),
                "preferences": pref}
    revision = hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()
    return {"root": str(root), "revision": revision, "summary": summary, "errors": errors,
            "core": kwargs, "scientific": scientific, "external": external, "preferences": selected_pref,
            "automatic": manifest.get("auto_update_latest", True)}


def preview(root, *, emit=lambda text: None):
    plan = inspect_configuration(root, emit=emit)
    return {key: plan[key] for key in ("root", "revision", "summary", "errors")}


def install(root, source, revision, *, shortcut=False, emit=print):
    if not isinstance(source, (str, Path)) or not isinstance(revision, str):
        raise ValueError("Choose a ready source workspace and refresh its configuration preview")
    source, _ = core.read_installation(Path(source))
    root = core.validate_destination(Path(root))
    if root == source or root.is_relative_to(source) or source.is_relative_to(root):
        raise ValueError("Choose a separate new workspace folder outside the source workspace")
    plan = inspect_configuration(source, emit=emit)
    if plan["revision"] != revision:
        raise ValueError("Source configuration changed. Refresh its preview before installing.")
    if plan["errors"]:
        raise ValueError("; ".join(plan["errors"]))
    destination = core.Installer(root, **plan["core"], shortcut=shortcut, emit=emit).run()
    try:
        if plan["scientific"]:
            scientific_updates.update_scientific(destination, plan["scientific"], auto_update_latest=plan["automatic"], emit=emit)
        if plan["external"]:
            install_plugins(destination, external=plan["external"], emit=emit)
        scientific_updates.save_automatic_updates(destination, plan["automatic"])
        current = preferences.read_preferences(destination)
        preferences.save_preferences(destination, plan["preferences"], current["revision"])
        emit("New workspace configured. Studies and data files were not copied.")
    except Exception:
        _, manifest = core.read_installation(destination)
        manifest["status"] = "failed"
        (destination / core.MARKER).write_text(json.dumps(manifest, indent=2) + "\n")
        raise
    return destination
