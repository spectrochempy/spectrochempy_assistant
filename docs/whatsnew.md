# What's new

## Unreleased

- **Delegate a scientific question from Codex.** The optional MCP Gateway
  uses a locally approved study, provider, model and session budget.
- **Ask an AI model about one study.** The optional `spectrochempy-agent chat`
  command offers read-only access through OpenAI Responses or Mistral after
  you approve the transfer and set session limits.
- **Diagnose a local MCP connection.** The optional `spectrochempy-agent doctor`
  command checks Desktop and independent JupyterLab projects without an AI account.

## 0.1.0-beta.3

**For demonstration and feedback only.** Workflow is an early prototype.
Expect substantial changes. Do not use this beta for production work.

- **New Desktop workspaces default to RC.** The installer selects the newest
  published SpectroChemPy release candidate. Existing workspaces and copies
  of their configuration keep their channel choices.

- **Search the gallery** by method or dataset from Desktop Home or Study tools.
  Import a notebook into its own study and review the proposed workflow.
- **Compare notebook runs across methods.** Inspect available model settings,
  diagnostics and output shapes alongside code and figures.

- **Compare two PCA fits with the included FTIR example.** Choose **Preview
  demo** or **Example study** on Desktop Home. Follow the notebook to see
  what a third component adds to the first two.
- **Build a workflow from the notebook.** Review suggested steps, link cells
  and rerun from an edit. Compare saved code and plots above the Workflow
  and Project tabs. Use **Record trial…** to keep datasets and observations.

- **Work on the live notebook with an external agent.** MCP clients can edit
  and run cells and explicitly save the full notebook, including pending edits.
  Desktop grants editing and execution separately. Agents can inspect outputs,
  figures and live scientific objects.
- **Work with studies and guides directly in JupyterLab.** The panel keeps the
  notebook, notes, data, selected source and guide steps together. Desktop and
  the panel retire integrated chat and its provider settings. Set up optional
  MCP clients in Desktop under **Settings → External agents**.
- **Keep earlier workspace history.** Upgrades preserve existing notebooks,
  data, conversation files, unsent draft records and provider settings.

## 0.1.0-beta.2

- **Connect from your own agent.** Configure the local MCP connection once in
  Assistant Settings under **AI connectors**. Copy settings for Codex, Claude
  Code, OpenCode, Mistral Vibe or another local MCP client. Ask your agent to
  start Assistant if needed and open a study by name.
- **Read the open notebook.** Your agent can read saved study guidance and
  source selection, plus live notebook cells and text outputs, including
  unsaved edits. Each conversation can work with its chosen study while you
  switch tabs. Reading leaves the notebook and kernel untouched.
- **Return to Assistant Home.** The Home button works while JupyterLab is
  opening a study. Open notebooks and unsaved edits stay available. In Settings,
  **Back to Home** is in the workspace bar.

## 0.1.0-beta.1

First experimental beta of SpectroChemPy Assistant.

- **Organize studies:** keep a Jupyter notebook, study notes and results together.
- **Use existing data:** reference measurement folders without copying the files.
- **Work in JupyterLab:** navigate studies, data and guides while keeping room for the notebook and its study chat.
- **Choose optional AI:** configure Jupyternaut or external connectors such as Codex, Claude Code, Mistral Vibe and OpenCode.
- **Adapt guides:** select guidance as context for the agent and keep study-specific adaptations.
- **Manage software:** configure scientific packages and review application and workspace updates separately, with installation on request.
- **Find help:** read the included application guide and access scientific documentation and learning resources.

Guides and agent supervision remain experimental. Inspect scientific results and
keep reproducible notebooks; the beta label is not scientific validation.
