---
name: assistant-interface-design
description: Design or revise SpectroChemPy Assistant user flows and interface behavior in its configurator, JupyterLab panel or future VS Code integration, incorporating feedback from real trials. Use the notebook skill instead for scientific notebook authoring alone.
---

# SpectroChemPy Assistant interface design

Design for a scientist starting or continuing an actual study. Keep the software
setup understandable without making the user learn Python packaging, MCP or ACP.
This skill guides interface work; it does not authorize publishing, installing a
model, connecting an account or changing an unrelated client.

Read the repository AGENTS.md and CONTRIBUTING.md. Check the existing interface
and [provisional roadmap](../../../docs/roadmap.md) before proposing a flow: some
features described there are planned, not implemented. Read the relevant section
of [client adapters](references/client-adapters.md) for the client being changed.

## Start from the user's action

Identify the task, entry point, current state, successful result and recovery
path. For a narrow edit, a short description is enough; do not turn every change
into a full redesign. Work with the existing components unless the request calls
for a new design. An interactive mockup can clarify an ambiguous layout, but
label it as a mockup and verify the implemented behavior separately.

Preserve these established product decisions unless the user changes them:

- Product name: **SpectroChemPy Assistant**, including configurator and launchers.
- Interface text is English. Conversations and notebook explanations can follow
  the user's chosen language; the interface language does not fix that language.
- Creating a workspace and managing an existing workspace are distinct flows.
  Workspace means the installed scientific environment; study means a research
  folder containing a notebook, context/history and results.
- A study offers a concise notebook and separate study notes for detailed context;
  resolve both filenames from study.json.
  External data can stay outside the workspace; a link is access, not a copy or
  read-only protection. Keep that distinction visible where the user chooses it.
- Guides are readable references and editable study copies. Updating the
  catalogue must not overwrite an adaptation. Guide availability and detected
  prerequisites are not scientific validation.

Use a clear primary action for the current task. Avoid competing controls that
appear to do the same thing. Installation, provider sign-in and opening a chat
are different actions; explain their relationship rather than duplicating an
unexplained selector. Keep advanced version/source options accessible without
making them prerequisites for ordinary use.

## Show state and consequences

Expose what the user needs to act: selected workspace/study, operation in
progress, useful next action and an actionable failure message. Launching
JupyterLab takes time: show its starting state until readiness or failure. Keep
progress and primary actions visible while explanatory content can scroll.
Do not label a queued launch as ready.

For AI, distinguish installed executable, provider authentication, selected
agent/model and a successful message. A --version check proves only local command
availability. The small local-model experiment was withdrawn after user trials;
do not offer model downloads or revive it without an explicit new request.
Remember an explicitly selected connector for later chats, show unavailability
and preserve explicit choices in already-open chats. Never silently switch to
another provider after failure. Guide context does not train a model, and opening chat
does not execute a notebook.

Preserve explicit save/restart choices: Save and continue, I have saved -
continue, or Cancel. Cancellation leaves the operation unapplied. Keep data and
study edits outside software rollback/uninstall. Show the affected installed
workspace before a destructive software action; avoid prompts for routine
navigation. Do not add a blanket permission dialogue for harmless UI changes.

## Visual direction

Build on the existing SpectroChemPy logo, typography and documentation palette.
Use proportional, readable native fonts with fallbacks; inspect accented text,
paths and glyphs on the actual client. Use hierarchy and spacing before adding
more explanations. Short secondary text should leave room for the working area.
Do not freeze incidental colours, dimensions or screenshots as universal rules.

Use host-native focus, keyboard, theme and accessibility behavior. Distinguish
status using text as well as colour. Keep labels and important buttons readable
in a small window or narrow sidebar; use scrolling for secondary content rather
than hiding the main action. Verify a visual change in its rendered interface,
not solely by reading CSS or checking that a string exists.

## Validate the affected flow

Use existing relevant checks and exercise the real boundary being changed.
For launcher/configuration changes, test native command execution, not only the
rendered command string. For a changed study/guide action, verify what was
written and that an existing adaptation, notebook and original data survived.
For a visual-only change, a targeted rendered check can be sufficient; avoid
new tests that merely mirror wording or implementation details.

Report the actual client, OS, window/sidebar size and environment exercised.
Separate local tests, hosted CI, authenticated model trials and scientific
qualification. A JupyterLab mock or Linux result does not qualify VS Code or
Windows. Keep untested scope explicit without claiming that every client must
be tested for a client-specific edit.

## Evolve from trials

Use [feedback handling](references/feedback.md) when a trial motivates a change.
Record the observation separately from the proposed explanation and chosen fix.
An explicit user decision can update this skill; a one-off workaround should
usually stay with the affected code or trial record. Update superseded guidance
instead of accumulating contradictory rules. Preserve user intent over a
previous layout preference.
