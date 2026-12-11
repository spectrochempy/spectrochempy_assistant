"""Reinstall a workspace configuration, never clone its environment or studies."""

import hashlib
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from packaging.version import Version

from scpy_installer import core, preferences, scientific_updates
from scpy_installer.connectors import AGENTS
from scpy_installer.management import connector_state, inspect_extensions, normalize
from scpy_installer.plugins import external_plugin, install_plugins
from scpy_installer.versions import validate_selection

AI_FILE = "config/jupyter-data/jupyter_ai/config.json"
PERSONA_FILE = "config/assistant-ai.json"
MODEL_FIELDS = {"model", "model_id", "temperature", "top_p", "max_tokens", "max_completion_tokens", "timeout", "api_base", "base_url", "api_version", "organization"}


def _read(root, relative):
    path = root / relative
    if not path.resolve().is_relative_to(root) or any(p.is_symlink() for p in (path, *path.parents) if p != root.parent):
        raise ValueError("Configuration inputs must be regular files inside the source workspace")
    if not path.exists():
        return {}, None
    if not path.is_file() or path.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("Configuration file is unavailable or too large")
    raw = path.read_bytes()
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Unrecognized workspace configuration")
    return value, hashlib.sha256(raw).hexdigest()


def _model_fields(value):
    if not isinstance(value, dict):
        return {}
    result = {}
    for key in MODEL_FIELDS & value.keys():
        item = value[key]
        if not isinstance(item, (str, int, float, bool)) or isinstance(item, str) and len(item) > 500:
            continue
        if key in {"base_url", "api_base"}:
            url = urlsplit(str(item))
            if url.scheme not in {"http", "https"} or not url.netloc or url.username or url.password or url.query or url.fragment:
                continue
        result[key] = item
    return result


def _ai_settings(value):
    # Positive field lists: never copy headers, api_keys, env, commands or sessions.
    result = {key: value[key] for key in ("model_provider_id", "embeddings_provider_id", "completions_model_provider_id")
                  if key in value and (value[key] is None or isinstance(value[key], str) and len(value[key]) < 300)}
    if isinstance(value.get("send_with_shift_enter"), bool):
        result["send_with_shift_enter"] = value["send_with_shift_enter"]
    for key in ("fields", "embeddings_fields", "completions_fields"):
        if key in value:
            result[key] = _model_fields(value[key])
    if isinstance(value.get("custom_models"), list):
        models = []
        for model in value["custom_models"]:
            if not isinstance(model, dict):
                continue
            copied = {key: model[key] for key in ("id", "name", "model_id") if isinstance(model.get(key), str) and len(model[key]) < 300}
            if set(copied) != {"id", "name", "model_id"}:
                continue
            copied["params"] = _model_fields(model.get("params"))
            models.append(copied)
        result["custom_models"] = models
    result["api_keys"] = {}
    return result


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
    agents = connector_state(root).get("agents", [])
    if any(name not in AGENTS for name in agents):
        raise ValueError("An installed connector is not supported by this application")
    summary.append("AI connectors: " + (", ".join(AGENTS[name]["label"] for name in agents) or "none"))
    pref = preferences.read_preferences(root)
    selected_pref = {key: pref[key] for key in ("datadir", "csv_delimiter")}
    data_folder = Path(pref["datadir"])
    if not data_folder.is_dir() or not os.access(data_folder, os.R_OK | os.X_OK):
        errors.append("The referenced data folder is unavailable. Reconnect it or create with defaults instead.")
    summary += [f"Data folder reference: {pref['datadir']} (files are not copied)", f"CSV separator: {pref['csv_delimiter']!r}"]
    ai, ai_digest = _read(root, AI_FILE)
    persona, persona_digest = _read(root, PERSONA_FILE)
    if persona and (set(persona) != {"persona_id", "name"} or not re.fullmatch(r"jupyter-ai-personas::[A-Za-z0-9_-]+::[A-Za-z0-9_]+", str(persona.get("persona_id", ""))) or not isinstance(persona.get("name"), str)):
        errors.append("The preferred AI persona configuration is unrecognized.")
    summary += ["AI interface: " + ("installed" if manifest.get("ai") else "not installed"),
                "Known model/provider settings are copied without API keys, headers, account files or conversation state. Other advanced fields need review.",
                "Channels are resolved again in the new environment; this is not a byte-for-byte environment clone."]
    evidence = {"manifest": manifest, "plugins": sorted(inventory["plugins"], key=lambda row: normalize(row["id"])), "packages": sorted(inventory["packages"], key=lambda row: normalize(row["name"])),
                "preferences": pref, "ai_digest": ai_digest, "persona_digest": persona_digest, "agents": agents}
    revision = hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()
    return {"root": str(root), "revision": revision, "summary": summary, "errors": errors,
            "core": kwargs, "scientific": scientific, "external": external, "preferences": selected_pref,
            "ai": bool(manifest.get("ai")), "connectors": agents, "ai_settings": _ai_settings(ai) if ai_digest else None,
            "persona": persona if persona_digest else None, "automatic": manifest.get("auto_update_latest", True)}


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
    destination = core.Installer(root, **plan["core"], ai=plan["ai"], connectors=plan["connectors"], shortcut=shortcut, emit=emit).run()
    try:
        if plan["scientific"]:
            scientific_updates.update_scientific(destination, plan["scientific"], auto_update_latest=plan["automatic"], emit=emit)
        if plan["external"]:
            install_plugins(destination, external=plan["external"], emit=emit)
        scientific_updates.save_automatic_updates(destination, plan["automatic"])
        current = preferences.read_preferences(destination)
        preferences.save_preferences(destination, plan["preferences"], current["revision"])
        for relative, value in ((AI_FILE, plan["ai_settings"]), (PERSONA_FILE, plan["persona"])):
            if value is not None:
                path = destination / relative
                if not path.resolve().is_relative_to(destination) or path.is_symlink():
                    raise ValueError("The new configuration path must stay inside its workspace")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
                path.chmod(0o600)
        emit("New workspace configured. Reconnect AI accounts if required; studies and data files were not copied.")
    except Exception:
        _, manifest = core.read_installation(destination)
        manifest["status"] = "failed"
        (destination / core.MARKER).write_text(json.dumps(manifest, indent=2) + "\n")
        raise
    return destination
