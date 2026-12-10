# Provisional roadmap

Status: experimental prototype, 10 December 2026. Priorities may change as users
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

## Continue: specialized desktop prototype

The chosen investigation direction is a SpectroChemPy Assistant application
based on JupyterLab Desktop. A local source prototype is available, including integrated workspace settings;
a packaged desktop distribution remains a subsequent step. Reuse the
Python workspace manager and the existing JupyterLab extension rather than
reimplementing installation, studies, guides or scientific processing.

The initial source audit targets upstream revision
`9107ff402a715a38eb82fc04e62a8802614b0b37`:

- [WelcomeView](https://github.com/jupyterlab/jupyterlab-desktop/blob/9107ff402a715a38eb82fc04e62a8802614b0b37/src/main/welcomeview/welcomeview.ts)
  provides a separate welcome surface for Recent studies, Open study, New study
  and Manage software. Keep workspace versions and update state visible there.
- [SessionWindow](https://github.com/jupyterlab/jupyterlab-desktop/blob/9107ff402a715a38eb82fc04e62a8802614b0b37/src/main/sessionwindow/sessionwindow.ts)
  distinguishes owned local servers from external connections. Investigate
  attaching the embedded Lab view to a loopback server owned by our manager;
  present it as a local managed workspace, not a remote service.
- The upstream [server lifecycle](https://github.com/jupyterlab/jupyterlab-desktop/blob/9107ff402a715a38eb82fc04e62a8802614b0b37/src/main/server.ts)
  must not replace our save/detach/guarded-stop protocol. The desktop controller
  must remain available independently of the scientific Python it updates.

First implement a local Linux fixture trial: show the welcome page, select an
existing managed workspace, launch through its existing Python launcher and
open a fixture study in embedded, multi-document JupyterLab. Reuse one managed
server for studies in the same workspace. Keep the current configurator usable.
Use a distinct application identity and profile from standard JupyterLab Desktop;
retain upstream licensing and keep server tokens out of displayed history/logs.
Expose narrow typed desktop actions rather than arbitrary shell execution.

The prototype passes only after checking these boundaries in the running app:

1. The welcome page works with the scientific environment stopped or unavailable.
2. Opening and reopening a study preserves notebook, notes, active guides,
   selected source, native chat history and unsent input, without submitting AI
   requests. Resolve document paths from study metadata.
3. Closing, switching or maintaining a session preserves the explicit
   save/manual/cancel choice and the existing browser handover protections.
   Returning home does not implicitly terminate the workspace server.
4. An update and recovery in a disposable workspace leave the welcome page
   usable and preserve study documents and original data.

Source inspection alone does not establish runtime compatibility. Linux embedded
authentication, extension loading, orderly chat/draft restoration and basic
lifecycle boundaries have local fixture evidence in [Desktop](desktop.md).
Actual package replacement/rollback in the embedded client remains unqualified. Windows/macOS builds, signing, distribution and the ongoing
cost of maintaining upstream adaptations are subsequent decision gates.

## Continue: choose AI once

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
