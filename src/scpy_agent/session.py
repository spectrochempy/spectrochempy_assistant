"""Local consent, exact study selection and the read-only CLI session."""

import asyncio

from .backend import BackendFactory, Budget, Usage
from .connection import CALL_TIMEOUT, connect
from .policy import AgentFailure, StudyPolicy, local_call
from .providers import KEY_NAMES, configured_keys, provider_backend, provider_endpoint


async def chat(config, options, *, read, echo, make_backend=provider_backend):
    if options.live and config.mode == "project-saved":
        raise AgentFailure("consent_required", "Live cell source requires a running Desktop or JupyterLab project.")
    try:
        async with connect(config) as mcp:
            await run_chat(mcp, config.mode, options, read=read, echo=echo, make_backend=make_backend)
    except (AgentFailure, ImportError):
        raise
    except Exception:  # noqa: BLE001 - Keep launcher and provider internals out of errors.
        raise AgentFailure("mcp_error", "The scientific session could not be established or closed cleanly.") from None


async def bind_study(mcp, mode, options, *, read, echo):
    async with asyncio.timeout(CALL_TIMEOUT):
        inventory = await mcp.list_tools()
    tools = {item.name: item for item in inventory}
    required = {"connect_assistant", "list_studies", "bind_study", "get_study_context"}
    if options.notes:
        required.add("read_study_notes")
    if options.live:
        required.update({"read_open_notebook", "read_notebook_cell"})
    if len(tools) != len(inventory) or "delegate_analysis" in tools or not required <= tools.keys():
        raise AgentFailure("mcp_error", "Update the local Assistant MCP launcher or check the selected data categories.")
    connect_args = {}
    if mode == "desktop":
        properties = tools["connect_assistant"].inputSchema.get("properties", {})
        flag = properties.get("start_desktop") if isinstance(properties, dict) else None
        if not isinstance(flag, dict) or flag.get("type") != "boolean":
            raise AgentFailure("mcp_error", "Open Assistant Desktop and use an updated MCP launcher.")
        connect_args["start_desktop"] = False
    connected = await local_call(mcp, "connect_assistant", connect_args)
    if connected.get("status") != "connected" or connected.get("workspace_selected") is not True:
        raise AgentFailure("mcp_error", "Enable MCP access and select the Assistant workspace locally.")
    expected_mode = {"project-live": "jupyterlab", "project-saved": "saved"}.get(mode)
    if expected_mode and connected.get("mode") != expected_mode:
        raise AgentFailure("mcp_error", "The project MCP mode does not match the selected mode.")

    listing = await local_call(mcp, "list_studies", {})
    studies = listing.get("studies")
    if not isinstance(studies, list) or not all(isinstance(item, dict) for item in studies):
        raise AgentFailure("mcp_error", "The local workspace returned an invalid study list.")
    choices = [item for item in studies if isinstance(item.get("study_id"), str) and item["study_id"]]
    if options.study_id is None:
        if not choices:
            raise AgentFailure("study_changed", "The selected workspace has no studies with saved IDs.")
        for number, item in enumerate(choices, start=1):
            echo(f"{number}. {item.get('title', '')!r} ({item['study_id']!r})")
        try:
            choice = int(read("Study number: "))
        except ValueError:
            choice = 0
        if not 1 <= choice <= len(choices):
            raise AgentFailure("consent_required", "No study was selected.")
        study_id = choices[choice - 1]["study_id"]
    else:
        study_id = options.study_id
    matches = [item for item in choices if item["study_id"] == study_id]
    if len(matches) != 1:
        raise AgentFailure("study_changed", "Select one unambiguous exact study ID from the local workspace.")

    bind_args = {"study_id": study_id}
    if mode == "desktop":
        workspace_id = listing.get("workspace_id")
        if not isinstance(workspace_id, str) or not workspace_id:
            raise AgentFailure("mcp_error", "Update the Desktop MCP launcher to bind the active workspace.")
        bind_args["workspace_id"] = workspace_id
    target = await local_call(mcp, "bind_study", bind_args)
    if (target.get("study_id") != study_id or not isinstance(target.get("notebook"), str)
            or target["notebook"] != matches[0].get("notebook")
            or not isinstance(target.get("study_handle"), str) or not target["study_handle"]):
        raise AgentFailure("study_changed", "The selected study changed. Connect again.")
    return target, matches[0].get("title", ""), bind_args.get("workspace_id")


def describe_transfer(options, target, title, echo):
    categories = ["saved workflow and source alias"]
    if options.notes:
        categories.append("saved notes")
    if options.live:
        categories.append("live notebook source including unsaved edits")
    echo(f"Study {title!r} ({target['study_id']!r}), provider {options.provider}, "
         f"model {options.model!r}, destination {provider_endpoint(options)}.")
    echo(f"Sends your prompts and: {', '.join(categories)}.")
    echo("Review the saved workflow and the text you share for confidential data. "
         "Masking uses known identifiers and heuristics for common formats.")
    echo(f"Local session limits: {options.request_budget} API attempts, {options.token_budget} reported tokens. "
         "A final response can exceed the token limit.")
    if options.provider == "ollama":
        authentication = "uses OLLAMA_API_KEY" if options.ollama_auth else "uses no API key"
        echo(f"Ollama {authentication}. Use a locally installed model with the server's cloud features disabled.")
    else:
        echo("The provider may charge for requests.")


async def run_chat(mcp, mode, options, *, read, echo, make_backend: BackendFactory):
    target, title, _ = await bind_study(mcp, mode, options, read=read, echo=echo)
    keys = configured_keys()
    key = keys[options.provider]
    policy = StudyPolicy(mcp, target, notes=options.notes, live=options.live, secrets=keys.values())
    await policy.verify()
    budget = Budget(options.request_budget, options.token_budget)
    describe_transfer(options, target, title, echo)
    if read("Type SEND to approve this transfer and API usage: ") != "SEND":
        raise AgentFailure("consent_required", "No provider request was authorized.")
    if not key:
        raise AgentFailure("authentication_failed", f"Set {KEY_NAMES[options.provider]} in the agent process.")
    await policy.verify()
    usage = Usage()
    async with make_backend(options.provider, options.model, key) as backend:
        echo("Enter a question, /usage, /reset, or /quit. History is kept in memory.")
        while True:
            try:
                question = read("Study > ").strip()
            except EOFError:
                return
            if not question:
                continue
            if question == "/quit":
                return
            if question == "/usage":
                echo(usage.summary())
                continue
            if question == "/reset":
                backend.reset()
                echo("Conversation cleared. Session usage still counts toward the limit.")
                continue
            if len(question.encode("utf-8")) > 8192:
                echo("Use a question of at most 8192 UTF-8 bytes.")
                continue
            before = usage.requests
            try:
                answer = await backend.run(question, policy, usage, budget)
                echo(answer.text)
                if answer.sources:
                    echo(f"Evidence read this turn: {', '.join(answer.sources)}")
            finally:
                if usage.requests != before:
                    echo(usage.summary())
