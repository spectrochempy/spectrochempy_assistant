# Provisional roadmap

Status: experimental prototype, 8 December 2026. Priorities may change as users
try it. This is a working direction, not a release schedule.

## Already available locally

The configurator creates and manages private scientific workspaces, installs
released plugins and optional AI connectors, supports explicit save/restart
choices and local software recovery. JupyterLab offers a SpectroChemPy Assistant
panel for studies, external data and 24 editable workflow guides. English and
French study scaffolds are available. See [validation](validation.md) for limits.

## Next: development plugin sources

For each official plugin, offer a released version, an official GitHub
branch/tag/commit or a local source directory. Resolve and record the actual
commit, build a wheel and check dependencies against the installed core.
Use private Git when necessary. Do not silently upgrade the core to satisfy a
plugin. A managed replacement needs a restore point and the normal explicit
save/restart flow. Test returning to the earlier plugin version and preserving
studies/data. External Git sources can follow after the official-plugin path.

## Next: choose AI once

Remember a workspace's preferred installed agent/persona and model, then select
it in new chats without a repeated manual choice. Distinguish executable
availability, provider login and a successful model request. Preserve explicit
user choices in existing chats. If the selected backend is unavailable, show
that state and offer alternatives; do not silently send data to another provider.
Verify behavior after restart and in a new browser session.

A Jupyternaut default model and a chat's selected ACP persona are different
settings. The installed Jupyternaut exposes initial_language_model, but that
alone does not select Codex/Claude/Mistral/OpenCode in every chat. Qualify against
the pinned Jupyter AI/chat versions before choosing the implementation.

## Explore: an optional local LLM

Start with a small local model for finding a guide, explaining a step and
helping phrase a request. Notebook editing/execution via tools is a separate
capability to test, not an assumed property of a small conversational model.

Candidate runtimes include an existing Ollama service or a private local
OpenAI-compatible server. No runtime/model choice is finalized. Evaluate model
licence, CPU/RAM/GPU support, download size, response time, context capacity and
French/English quality before selecting a default. Installing the Assistant
must not download a model automatically.

The desired startup behavior is opt-in: start the configured local service,
check readiness and open the preferred chat. Make common scientific guidance
and a compact guide index available; add the selected guide and study adaptation
when relevant. This supplies context, not model training. Loading all 24 full
guides into every request is not a requirement. No notebook cells run on startup.

Acceptance needs a named model/version and hardware, repeatable FR/EN trials,
visible missing-model/startup errors, an option to disable autostart, and a
check that a local-only session sends no requests to external model services.
There is no local-model benchmark or authenticated model trial yet.

References: [Jupyternaut configuration and Ollama](https://jupyter-ai.readthedocs.io/en/v3.0/users/jupyternaut/),
[Ollama tool calling](https://docs.ollama.com/capabilities/tool-calling).

## Continue: scientific and platform qualification

Execute representative general/NMR/IRIS guides against recorded package and
data versions, compare raw and processed results, preserve data and qualify
limitations. Test real coding-agent notebook creation in separate FR/EN sessions.
Run and resolve native Linux/Windows/macOS CI, then real-user installation trials.
Add reproducible environment locking and improve interrupted-update recovery.

## Later: other clients and documentation

Start VS Code with existing study folders, guides and the same scientific
kernel; design a dedicated panel only after validating that path. Prepare RTD
previews and navigation with the main SpectroChemPy documentation, then publish
only after maintainer approval. Colab remains a separate future investigation.
