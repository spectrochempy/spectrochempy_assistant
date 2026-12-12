# Provisional roadmap

Status: experimental prototype, 11 December 2026. Priorities may change with
user feedback. This is a working direction, not a release schedule. Planned
features below are not promises or claims of implementation.

## Beta.3 preview and main

The [beta 3 release](releases/spectrochempy_assistant-v0.1.0-beta.3.md)
extends the Desktop MCP connection with notebook editing, execution and
explicit saving. The [beta 2 release](releases/spectrochempy_assistant-v0.1.0-beta.2.md)
introduced the local Desktop connection and the independent extension wheel.

### Beta.1 interface baseline

[spectrochempy_assistant 0.1.0-beta.1](https://github.com/spectrochempy/spectrochempy_assistant/releases/tag/spectrochempy_assistant-v0.1.0-beta.1)
established the interface baseline. Installers target Ubuntu/Debian Linux
x64, Windows x64, macOS Apple Silicon and macOS Intel. The release page records
publication status, exact assets, source revision and platform checks. The
extension and scientific guides remain experimental.

The preview embeds JupyterLab and provides studies, native study chats,
workspace/software settings, optional AI connectors, scientific plugins,
preferences and software restore points. The existing Assistant extension
provides data access and editable workflow guides. Opening a study does not
execute its notebook or send an AI message.

This release brings together:

- Redesigned Desktop Home and integrated workspace settings, with System,
  Light and Dark themes, recent studies and software/connector management.
- A synthetic FTIR preview and an editable example study, plus navigation to
  documentation, the gallery and project resources inside Desktop.
- Import of published gallery notebooks into a new study. Outputs are cleared;
  required external data and scientific plugins must be supplied separately.
- A compact study panel in JupyterLab: current study, data, collapsible guides
  and study chat when configured; Home returns directly to Desktop welcome.
  Jupyternaut is configurable independently of external agent connectors.
- A compact JupyterLab sidebar enabled by default in Desktop, with native
  open-tab and running-session sections in the file browser. The full layout
  remains available through View → Compact Assistant sidebar.
- Release-candidate CI configured for all four native installer targets.

A release is a fixed snapshot; `main` can receive later changes. Source updates
do not replace an installed application or its workspace extension. Consult the
release's source and validation records before assuming a main feature is
included. See [Desktop](desktop.md), [studies](studies.md) and
[installer qualification](desktop-installers.md) for current behavior and limits.

Native installed-application checks cover Home/logo, the bundled controller and
disposable study creation through IPC. They do not qualify full scientific
workflows, authenticated AI sessions or real downloaded-app security behavior.
Builds remain unsigned and macOS builds are not notarized. Each release
records its own four-platform results; earlier checks are not a substitute.

## Priority 1: make everyday work reliable

The `0.1.0-beta.1` preview includes a more compact study panel and Desktop
Home, offline application help and What's new, and an Updates page separating
application installer handoff from workspace software maintenance. Workspaces…
offers creation, opening an existing workspace, or reusing its supported
configuration without copying studies, data or credentials. Release qualification
covers all four native installer targets; a local Linux trial is not
cross-platform installation evidence. Continue work on guide qualification and
agent supervision independently of the beta interface label.

Continue qualifying installation, provider connection, study switching,
saving, restart and software recovery on the supported platforms. Preserve
notebooks, notes, original data, chat history and unsent drafts. Keep the
explicit Save and continue / I have saved - continue / Cancel choices;
returning Home must not stop a working server implicitly.

The application and its scientific environments remain separate. The existing
manager supports independent Stable, RC, Latest and pinned scientific sources,
compatibility checks and local restore points. Improve interrupted-update
recovery and reproducible environment locking; qualify actual package
replacement/rollback in the embedded client rather than inferring it from
controller or UI smoke checks. Keep Home usable when a scientific environment
is stopped or unavailable. See [management](management.md).

For AI, distinguish installed connector, authenticated provider, selected
agent/model and a successful message. Selection persistence already remembers
the last explicitly chosen persona for later chats, without replacing an open
chat's explicit choice or silently switching providers. Qualify real
Codex/Claude/Mistral/OpenCode sessions separately from offline fixtures. The
small local-model experiment remains withdrawn; no model download is planned.

Acceptance: representative study and maintenance journeys succeed with recorded
platforms and versions; cancelled or failed actions preserve user work and show
an actionable recovery path. Crash/power-loss recovery, multiple browser clients
and password-authenticated servers require their own checks.

## Priority 2: simplify guided analysis

The current catalogue contains 24 editable General, NMR and IRIS guides. Source
checks and availability do not make all of them scientifically qualified.
Existing editable steps, active-guide context and study adaptations provide a
basis for a smaller initial user experience; this simplification is planned.

- Keep free-form requests available without requiring a guide choice.
- Offer a small set of tested workflows prominently and make other guides
  accessible with an explicit experimental status.
- Allow entry at a relevant step, reusing verified notebook/kernel objects
  rather than repeating an entire workflow.
- For 1D NMR, start with opening data, inspecting the dataset/FID, plotting,
  transforming and phasing. Add further steps as evidence supports them.
- Record qualification against concrete inputs, package versions and guide
  revisions, not a universal “validated NMR” label.

Acceptance: a user can identify the intended step, its prerequisites and known
limits, continue an existing notebook and retain their adapted guide when the
catalogue changes. Guide selection never executes an analysis by itself.

## Priority 3: improve from real use

Plan an optional local feedback mechanism attached to an intervention or guide
step: “Works as expected” or “Report or correct a problem”, with an optional
comment. Associate feedback with guide revision, step, package versions and
available execution errors. Let an agent propose recording a correction from
the conversation, with user confirmation.

Keep technical execution separate from scientific satisfaction. Retain feedback
locally with a reviewable export; do not automatically transmit study data,
conversations or credentials. Feedback should inform proposed guide changes,
not rewrite shared instructions automatically or be described as model training.

Acceptance: feedback can be reviewed and exported with its context, without
forcing users to prepare a separate audit or include private study content.
This feedback interface is planned, not currently delivered.

## Priority 4: expand scientific coverage progressively

Use relevant gallery examples as starting points and adapt them to the selected
data and objective. Add missing methods or guidance only when the need is clear.
Qualify representative spectroscopy and 1D NMR workflows first, then extend to
other NMR and IRIS applications as evidence becomes available.

For each candidate workflow, record input provenance, guide/package revisions,
executed notebook, scientific review and limitations. Preserve raw and
intermediate data needed for comparison. Where useful, use fresh agent sessions
and French/English requests, followed by independent review. An executed
notebook, solver convergence or passing CI alone is not scientific acceptance.

Acceptance: user-facing qualification identifies the cases actually exercised
and the unresolved assumptions. Unsuccessful trials remain evidence for improving
the workflow; they are not relabeled as scientific successes.

## Priority 5: distribution and documentation

Prepare subsequent Desktop previews containing the newer main features, with
native builds and installed-application checks on Linux x64, Windows x64,
macOS ARM64 and macOS Intel. Investigate signing/notarization, native application
identity and real-user downloaded installation behavior. Application updates
remain separate from scientific-workspace updates.

Keep the README, release notes and documentation explicit about released versus
main-only behavior. Connect user documentation and RTD navigation with the main
SpectroChemPy documentation, and add screenshots for the supported journeys.

Acceptance: each release identifies its source, assets, checks and remaining
limits; users can choose the right installer and find instructions matching it.
A green build does not claim complete scientific or provider qualification.

## Outside the active roadmap

The active interface is the Desktop application with embedded JupyterLab and
the shared Assistant extension. A separate editor integration is outside the
active roadmap. Colab remains a separate future investigation. No PyPI
publication is configured or required to distribute the native previews.
