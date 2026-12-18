# What's new

## 0.2.0-alpha.5

- External MCP clients can list recorded Project trials and decisions and read
  their saved evidence by identifier.
- After editing 1D NMR phase, Desktop reminds you to check the plot legend.
  Contextual help explains when 1D overlays can omit `.real`.
- The user guide explains how to try a development build from GitHub.
- Debian packages include English and French AppStream metadata.

## 0.2.0-alpha.4

- Try **Help & resources → 1D NMR example · Adjust phase** in Desktop.
  Adjust the phase of a synthetic spectrum, update the notebook and rerun
  the plot. Can you spot the deliberately incorrect legend? Open
  **Help & results** to check it.
- Select a workflow step to find its notebook cell. Use **Help & results**
  to explore the method and inspect available results, including convergence
  diagnostics for MCR-ALS.
- Use **Add method…** to create an NMR experiment, transform a signal or
  correct its phase. Review the generated code before running it.

## 0.2.0-alpha.3

- Desktop can now update an alpha 1 workspace from Home before you open a
  study. It backs up the recognized launcher before migrating it. If the
  launcher was customized, the update stops and leaves it unchanged.
- On macOS, **Latest** can use Git from the standalone Command Line Tools
  when the selected Xcode cannot start Git. This leaves your system settings
  unchanged.

## 0.2.0-alpha.2

**Workflow remains experimental.** Try the FTIR example on synthetic data.

- Workflow recognizes more analysis and processing steps. Inspect calls in
  a dense Python cell and preview how to organize a cell or a notebook.
- New run records include the order and source of all cells, including
  unexecuted code and Markdown. Only executed cells supply results. Review
  sensitive content before running. Agents with study access can read history.
  Restored copies omit outputs, metadata and attachments.
- Desktop offers **Quit without saving**. Previously saved changes, including
  autosaves, remain on disk. Windows software updates have improved backup
  and rollback checks. Find licenses and credits under **Help → About**.
- The optional scientific MCP Gateway supports Ollama locally or at an
  explicitly approved private network endpoint. The scientific MCP client
  waits up to 90 seconds for its launcher by default. Adjust the wait with
  `--mcp-startup-timeout`.

## 0.2.0-alpha.1

**Workflow remains experimental.** Use copies of your data for evaluation.
The 0.2 series starts at alpha while workflow design evolves.

- **Follow long operations.** See elapsed time, installation steps and
  diagnostics. The Home banner shows the installed version.
- **Start a study from JupyterLab.** Choose a blank notebook or a gallery
  example. In the workflow editor, cancel changes or apply them together.
- **Check workspace updates.** Packaged Desktop now loads bundled HTTPS
  certificates for version checks and gallery requests.

- **Delegate a scientific question from Codex.** The optional MCP Gateway
  uses a locally approved study, provider, model and session budget.
- **Ask about a study from the terminal.** The optional `spectrochempy-agent chat`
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

- **Search the gallery** from Desktop Home or **+ New study… → Start from → Gallery example** in the study panel.
  Import a notebook into its own study and review the proposed workflow.
- **Compare notebook runs across methods.** Inspect available model settings,
  diagnostics and output shapes alongside code and figures.

- **Compare two PCA fits with the included FTIR example.** Choose **Preview
  demo** or **Example study** on Desktop Home. Follow the notebook to see
  what a third component adds to the first two.
- **Build a workflow from the notebook.** Review suggested steps, link cells
  and rerun from an edit. Compare saved code and plots in **Workflow**, below the methods. Use **Save to Project…** to keep datasets and observations.

- **Work on the live notebook with an external agent.** MCP clients can edit
  and run cells and explicitly save the full notebook, including pending edits.
  Desktop grants editing and execution separately. Agents can inspect outputs,
  figures and live scientific objects.
- **Work with studies and guides directly in JupyterLab.** The panel keeps the
  notebook, notes, data, selected source and guide steps together. Set up
  optional MCP clients in Desktop under **Settings → External agents**.

## 0.1.0-beta.2

- **Connect from your own agent.** Copy the local MCP settings into Codex,
  Claude Code, OpenCode, Mistral Vibe or another local MCP client. Ask your
  agent to start Assistant if needed and open a study by name.
- **Read the open notebook.** Your agent can read saved study guidance and
  source selection, plus live notebook cells and text outputs, including
  unsaved edits. Each agent can work with its chosen study while you
  switch tabs. Reading leaves the notebook and kernel untouched.
- **Return to Assistant Home.** The Home button works while JupyterLab is
  opening a study. Open notebooks and unsaved edits stay available. In Settings,
  **Back to Home** is in the workspace bar.

## 0.1.0-beta.1

First experimental beta of SpectroChemPy Assistant.

- **Organize studies:** keep a Jupyter notebook, study notes and results together.
- **Use existing data:** reference measurement folders without copying the files.
- **Work in JupyterLab.** Navigate studies, data and guides alongside the notebook.
- **Adapt guides:** select guidance as context for the agent and keep study-specific adaptations.
- **Manage software:** configure scientific packages and review application and workspace updates separately, with installation on request.
- **Find help:** read the included application guide and access scientific documentation and learning resources.

Guides and agent supervision remain experimental. Inspect scientific results and
keep reproducible notebooks; the beta label is not scientific validation.
