# Guides and optional AI

## Browse, copy and adapt a guide

Open the **Guides** tab in the SpectroChemPy Assistant panel. Select General,
NMR or IRIS and choose a guide. The bundled snapshot contains 24 guides.

- **Open guide** opens its reference Markdown and common guidance read-only.
- **Copy request** copies a self-contained request with the selected study and
  preferred output language. Paste it into the AI interface you use. If browser
  clipboard access is blocked, copy from the fallback dialog.
- **Adapt in study** copies `guide.md`, `COMMON.md` and `source.json` into
  `guides/<guide-id>/` in the selected study, then opens the editable guide.
  The provenance file records the catalogue version, source hash and requirements.

Existing study adaptations are reopened without overwriting your edits. Save an
adapted guide before copying its request; dirty open guide files block the copy
with a message. Catalogue updates do not overwrite study adaptations. Reference
guides remain English; requests ask for notebook explanations in the study's
chosen language. You can freely edit the copied request.

Prerequisite messages check the server environment and plugin API availability.
They do not certify another notebook kernel or scientifically validate an
analysis. A missing plugin does not prevent reading a guide and is never
installed automatically. Parameter ranges, baseline choices and interpretation
must be established for your data. The current snapshot is source-checked;
its scientific workflows have not been executed as a qualification campaign.

## Connect an AI agent

1. In workspace management, click **Install AI connectors...** and choose the
   connectors you want: Codex, Claude Code, Mistral Vibe and/or OpenCode.
2. Wait for installation, then click **Connect your AI...**.
3. Select an installed connector and use **Sign in** to open its own terminal
   authentication flow. If no terminal can be opened, copy the offered command.
4. Use **Check local connector** to verify its local executable. This checks the
   command/version; it does not prove account access or a successful model call.
5. Reopen JupyterLab after changing its extensions. Select the corresponding
   agent/persona in the installed AI interface, then paste a guide request.

Installing a connector does not create an account or provide model access.
Credentials belong to the provider's own login/configuration, not notebooks or
the study notes. Subscription and API access depend on that provider and connector;
the configurator does not convert an account subscription into API credit.
No authenticated model trial is claimed here. AI is optional and scientific
results still need inspection, reproducibility checks and human judgement.

The panel handles studies and guides; the chat is supplied by the separate AI
interface. Requests need not match a fixed sentence. Guides are editable starting
points, not a restriction to a closed list of scenarios. A coding agent needs
appropriate Jupyter editing/execution tools to actually build and execute cells;
copying a request alone performs no notebook processing.

## If the chat cannot see the open notebook

The notebook displayed in JupyterLab may contain unsaved changes that a generic
filesystem read cannot see. Use the Jupyter notebook tools to inspect its live
content. A starter notebook found on disk does not prove that the open notebook
is empty. Saving remains your choice; the Assistant does not silently save it.

The managed configuration discovers the actual MCP port for that Jupyter
process, including when several servers share one workspace. The native HTTP
connection retains chat/persona identity so commands target the originating
browser tab. Opening a guide does not establish this connection. Explicit custom
`PersonaManager.builtin_mcp_servers` and persona-manager class settings are preserved.

After updating the Assistant, close and reopen JupyterLab through the configurator
to apply the connection configuration. Already running agent sessions retain
their original tools; refresh the agent session after reopening. If tools remain
unavailable, inspect `logs/jupyter.log` for MCP startup/connection errors rather
than changing the notebook or repeating a scientific treatment.
