"""Typed Desktop adapter for the existing workspace services (no GUI imports)."""

from functools import partial
from pathlib import Path
from urllib.parse import urlencode

from scpy_installer import core, preferences, recovery, scientific_updates
from scpy_installer.connection import GUIDANCE, check_connector, start_login
from scpy_installer.connectors import AGENTS
from scpy_installer.management import connector_state, inspect_extensions, manage_extension
from scpy_installer.plugins import OFFICIAL, install_plugins
from scpy_installer.restart import apply_change
from scpy_installer.desktop_backend import _session_servers

READ_ACTIONS = {"overview", "preferences", "check-updates", "connector-check", "connection", "workspace-template"}
CHANGE_ACTIONS = {"scientific", "extension", "plugins", "connectors", "ai-interface", "restore"}
ACTIONS = READ_ACTIONS | CHANGE_ACTIONS | {"preferences-save", "automatic", "login", "install", "uninstall", "startup"}


def _mapping(value):
    if not isinstance(value, dict):
        raise ValueError("Choose a supported workspace action")
    return value


def overview(root, emit):
    root, manifest = core.read_installation(root)
    result = {"root": str(root), "status": manifest.get("status"), "ai": bool(manifest.get("ai")),
              "sources": scientific_updates.SOURCES, "policies": scientific_updates.policies(manifest),
              "automatic": manifest.get("auto_update_latest", True), "official": OFFICIAL,
              "agents": {key: {"label": value["label"], "guidance": GUIDANCE[key], "login_command": value["login"]} for key, value in AGENTS.items()},
              "snapshots": recovery.list_snapshots(root), "inventory": {"packages": [], "plugins": [], "connectors": []}}
    if manifest.get("status") == "ready":
        try:
            result["inventory"] = inspect_extensions(root, emit=emit)
        except Exception:
            result["inventory_error"] = "Installed versions could not be read. You can still inspect software restore points."
            try:
                result["inventory"]["connectors"] = [{"id": name, "name": AGENTS[name]["label"], "version": "Installed version unavailable"}
                                                       for name in connector_state(root)["agents"] if name in AGENTS]
            except (ValueError, OSError):
                pass
    return result


def execute(root, action, values=None, *, save_mode=None, emit=lambda line: None):
    if action not in ACTIONS:
        raise ValueError("Choose a supported workspace action")
    values = _mapping(values if values is not None else {})
    root = Path(root)
    if action == "install":
        if not isinstance(values.get("use_current_config", False), bool):
            raise ValueError("Choose a workspace configuration")
        if values.get("use_current_config"):
            from scpy_installer.workspace_template import install
            result = install(root, values.get("template_source"), values.get("template_revision"), shortcut=values.get("shortcut", False), emit=emit)
            return {"root": str(result)}
        channel = values.get("channel", "stable")
        if channel not in {"stable", "rc", "latest", "pinned", "source", "github"}:
            raise ValueError("Choose a supported SpectroChemPy source")
        version = values.get("version") if channel == "pinned" else None
        source = values.get("source") if channel == "source" else None
        ref = values.get("ref") if channel == "github" else "master" if channel == "latest" else None
        if channel in {"pinned", "source", "github"} and not (version or source or ref):
            raise ValueError("Enter the selected version, source folder or GitHub ref")
        result = core.Installer(root, shortcut=values.get("shortcut", False), emit=emit,
                                scp_channel=channel if channel in {"rc", "latest"} else None,
                                scp_version=version, scp_source=source, scp_github=ref).run()
        return {"root": str(result)}
    root, manifest = core.read_installation(root)
    if action == "overview":
        return overview(root, emit)
    if action == "workspace-template":
        from scpy_installer.workspace_template import preview
        return preview(root, emit=emit)
    if action == "preferences":
        return preferences.read_preferences(root)
    if action == "preferences-save":
        return preferences.save_preferences(root, values.get("values"), values.get("revision"))
    if action == "automatic":
        enabled = values.get("enabled")
        if not isinstance(enabled, bool):
            raise ValueError("Choose whether Latest components update automatically")
        scientific_updates.save_automatic_updates(root, enabled)
        return {"message": "Automatic Latest update preference saved. No kernel was restarted."}
    if action == "check-updates":
        selections = values.get("selections")
        if selections is not None:
            _mapping(selections)
        return scientific_updates.check_updates(root, selections, emit=emit)
    if action in {"login", "connector-check"}:
        agent = values.get("agent")
        if agent not in AGENTS or agent not in connector_state(root)["agents"]:
            raise ValueError("Choose an installed AI connector")
        if action == "login":
            start_login(root, agent)
            return {"message": "Sign-in terminal opened. Credentials stay in the agent terminal; no model message was sent."}
        return {"message": check_connector(root, agent)}
    if action == "startup":
        if not manifest.get("auto_update_latest", True) or manifest.get("status") != "ready":
            return {"message": ""}
        selected = {name: choice for name, choice in scientific_updates.policies(manifest).items() if choice["channel"] == "latest"}
        if not selected:
            return {"message": ""}
    servers = _session_servers(root)
    if action == "connection":
        if len(servers) != 1:
            raise ValueError("Open a study with one local JupyterLab server before copying its connection")
        server = servers[0]
        return {"url": f"http://127.0.0.1:{server['port']}/lab?" + urlencode({"token": server["token"]})}
    if action == "uninstall":
        if servers:
            raise ValueError("Stop JupyterLab safely before removing workspace software")
        return {"preserved": str(core.uninstall(root))}
    if action == "startup":
        if servers:
            return {"message": "Latest updates deferred while JupyterLab is running. Use Software to check and apply them with your save/restart choice."}
        checked = scientific_updates.check_updates(root, selected, emit=emit)
        selected = scientific_updates.startup_selection(checked)
        if not selected:
            return {"message": "Latest components are up to date."}
        action, values = "scientific", {"selections": selected, "automatic": True}
    if action == "scientific":
        selections = _mapping(values.get("selections"))
        automatic = values.get("automatic", True)
        if not isinstance(automatic, bool) or not selections:
            raise ValueError("Select scientific components to change")
        operation = partial(scientific_updates.update_scientific, root, selections, auto_update_latest=automatic, expected=values.get("expected"), emit=emit)
    elif action == "extension":
        operation = partial(manage_extension, root, values.get("kind"), values.get("component"), values.get("action"), source=values.get("source") or None, emit=emit)
    elif action == "plugins":
        official, external = values.get("official", []), values.get("external", [])
        if not isinstance(official, list) or not isinstance(external, list) or not all(isinstance(item, str) for item in official + external):
            raise ValueError("Choose plugin names or local plugin sources")
        operation = partial(install_plugins, root, official, external, emit=emit)
    elif action == "ai-interface":
        operation = partial(core.configure_existing, root, [], interface_only=True, emit=emit)
    elif action == "connectors":
        names = values.get("agents", [])
        if not isinstance(names, list) or not names or not all(isinstance(name, str) and name in AGENTS for name in names):
            raise ValueError("Choose one or more AI connectors")
        operation = partial(core.configure_existing, root, names, emit=emit)
    elif action == "restore":
        identifier = values.get("id")
        if not isinstance(identifier, str) or identifier not in {entry["id"] for entry in recovery.list_snapshots(root)}:
            raise ValueError("Choose a restore point belonging to this workspace")
        operation = partial(recovery.restore_snapshot, root, identifier, emit=emit)
    else:
        raise ValueError("Choose a supported workspace action")
    def stopped_operation():
        if _session_servers(root):
            raise ValueError("A JupyterLab server appeared before applying changes. No software changes were applied; retry with its save/restart choice.")
        return operation()
    apply_change(root, stopped_operation, servers, save_mode=save_mode, no_browser=True, desktop=True, emit=emit)
    return {"changed": True, "message": "Workspace software updated. Studies and original data were kept."}
