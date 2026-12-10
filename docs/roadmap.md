# Provisional roadmap

Status: experimental prototype, 8 December 2026. Priorities may change as users
try it. This is a working direction, not a release schedule.

## Already available locally

The configurator creates and manages private scientific workspaces, installs
released plugins and optional AI connectors, supports explicit save/restart
choices and local software recovery. JupyterLab offers a SpectroChemPy Assistant
panel for studies, external data and 24 editable workflow guides. English and
French study scaffolds are available. See [validation](validation.md) for limits.

## Scientific sources and update tracking

The configurator offers Stable, RC, Latest (official master) and pinned channels
for the core and official plugins. It records exact commits and wheel digests,
checks compatibility without an implicit core upgrade for a plugin-only request,
and creates a restore point before replacement. Latest tracking updates at
configurator startup by default; open JupyterLab sessions retain the explicit
save/restart choice. See [management](management.md) for limits and recovery.
Custom local wheels/projects remain available through Other plugins and the
existing source installation controls. Broader external Git sources can follow.

## Next: choose AI once

The small local-model experiment has been withdrawn after user trials. Use the
existing AI connectors instead; no local model is offered or downloaded.

The native-chat adapter now remembers the last explicitly chosen persona for
later chats and reloads, retaining each open chat's choice and exposing a missing
persona without fallback. Model and contributed agent controls stay available.
This is selection persistence, not a provider authentication check. Qualify real
Codex/Claude/Mistral/OpenCode sessions separately from the offline UI fixtures.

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
