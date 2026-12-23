# Guides and optional AI

## Activate complementary guides

Under **Workflow**, choose **+ Add method…**.

- **From notebook** runs **Analyze notebook** to review remaining suggestions. No cells run during analysis.
- **Import, inspect, and visualize** provides cell previews for reading,
  inspecting, plotting and saving data.
- **Custom step… (manual)** adds a reminder you can link to a cell yourself.

Existing methods remain editable. A study can contain up to eight methods.

Select a step to see guidance and its linked trials. New trials saved while
the step is current refer to it. Selecting a step runs no cells. Set its
status to **Done** or **Skipped** yourself, or choose **To do** to reset it.
**Next step** moves within the method. **Deselect step** clears the current
selection. Both keep your marks. Editing a step’s text resets its mark.
These marks are reminders for the researcher, independent of scientific validation.

For **Import, inspect, and visualize**, select **Read data** and use **Browse…**
to choose a file. Check the reader and output variable, then choose **Preview code…**
and **Insert cell**. The new cell appears below the selected cell and links to
the step. Run it yourself. **Next step** offers inspection, plotting and saving
in turn. Check the variable before each insertion. **Save dataset** writes a
native copy under `results/` and refuses to replace an existing file.
**Preview alternative…** adds another cell and keeps the previous one.
These templates work without AI and apply only to the original import steps.

In the study notebook, select a code or Markdown cell, choose a workflow
step and click **Link to this step**. You can link several cells to a step,
including a note explaining your choice. **Go to cell** returns to the cell
even after you move it. Selecting a linked cell offers **Show step**.
**Unlink** removes the bookmark and keeps the cell.

A **Workflow** combines one or more methods. Each method contains steps
linked to notebook cells. **Edit method…** changes that method alone.
The Assistant links recognized methods automatically without running cells.
Use **Review overlapping method** when methods share cells. Isolated plots
remain suggestions. Inspect the cells before choosing **Add to workflow**. Open **Workflow tools**
to analyze the notebook again, preview code, restore previous versions or pause
automatic linking. **Reset workflow…** clears the workflow and pauses automatic
linking for this study. Check **Automatically link recognized methods** to resume.
Use **Analyze notebook** to reconsider removed links. For remaining calls such as a separate data import, **Suggested steps**
can offer **Add & link** or **Link** in notebook order.
After Shift+Enter, the suggestion stays with the original cell. Click its
number to inspect the code. **Ignore** hides this suggestion for this version
of the cell. The local study context remembers up to 256 dismissal hashes.
**Analyze notebook** rescans existing cells without running them. Review links
individually. Edited or repeated methods may require manual linking. Detection
does not establish that a cell ran or that its result is scientifically valid.
A link stores the cell ID in the study context. It neither runs the cell nor
marks the step done. If a cell disappears, remove its link and choose a new
cell. You can use these controls without an AI service.

**Edit method…** lets you move or remove the method and edit, reorder, disable
or add steps. **Apply changes** saves the edits together. **Cancel** or
**Esc** discards workflow edits, including a pending removal. **Adapt in study** saves a separate guide copy immediately.
**Open guide** displays the reference. **Adapt in study** opens
a study copy shared by occurrences of that method. **Change…** under **Active context** selects a dataset already loaded in the kernel.

The focus, active guides, their order, edited steps and selected source are saved
automatically in `assistant-context.local.json` inside the study. They are restored
after closing the browser or restarting JupyterLab, including a different local
port. The panel shows saving or failure status; a failed restore is never silently
overwritten. Another window's newer context is protected against stale writes.
Keep final scientific choices in the notebook and study notes. Each study retains
its own context. The saved file contains source paths; exclude it when sharing
older studies (new studies ignore it in Git automatically).

Kernel objects, object identities and the manual live-variable choice are not
saved: the notebook kernel is inspected again when context is requested. Restoring
the plan does not reload data or execute cells. A restored file-browser layout does
not replace the source saved with the study; explicitly selecting another file or
folder does.

For the first NMR workflow, activate **NMR · Open and inspect**, then
**1D NMR · Process FID**. Select the acquisition in
the file browser. A single selected data item is included automatically; selecting
a notebook or guide document does not replace the last data selection.
Select the specific Bruker `fid` or `ser` file to include that verified NMR
target in the saved study context. Selecting a folder preserves the folder
reference and leaves the target open. An external agent can read the saved
context using `get_study_context`, list live objects using `inspect_kernel`,
and look up installed API names with `lookup_spectrochempy_api`.
The panel's **Change…** action can inspect datasets already loaded in the
current kernel. It leaves loaded data untouched and never saves a kernel
identity as evidence that an object is still live.

Active guides are reference context rather than instructions to repeat finished
work. A question about the API does not request notebook execution or validation.
For a requested reproducibility check, prefer a separate validation kernel. The
agent must not restart the working kernel merely to finish a guide; if that
restart is necessary, it needs explicit authorization. A check that was not run
must be reported as such, rather than claiming fresh-kernel reproducibility.

The agent must inspect the notebook and verify source, raw/processed domain,
coordinates and import options before reusing a FID. A restarted kernel invalidates
remembered objects. Changing processing settings should recompute the affected
spectrum from the preserved raw FID, rather than importing again or processing an
already transformed spectrum. Editable steps are instructions, not an execution
ledger or an automatic dependency engine. Selecting a guide or file does not run
an analysis. Notebook Markdown is minimal unless more explanation is requested.

**Open guide** opens the read-only reference. **Copy request** remains available
for external agents. **Adapt in study** optionally creates an editable
`guide.md`, `COMMON.md` and provenance `source.json` in `guides/<guide-id>/`.
Existing adaptations are never overwritten by catalogue updates. Save an adapted
guide before using it as context. Improvements to a study copy do not automatically
change the reference catalogue; promote them through editorial review.

Prerequisite messages check the server environment and plugin API availability.
They do not certify another notebook kernel or scientifically validate an
analysis. A missing plugin never triggers an implicit installation. No authenticated
model trial is claimed by the automated tests; inspect actual notebook results
and verify a full run in a fresh kernel before scientific use.

## Use an external agent through MCP

On Linux, use the installed `.deb` or `.rpm` for Desktop MCP setup. The portable AppImage
mounts its controller at a temporary path, so it cannot export a persistent
client configuration. You can also use the [independent extension](extension.md).

In Desktop, open **Settings → External agents**.
Select your client and copy its configuration. This enables access to this
Desktop profile from local MCP clients.

- For Claude Code, merge the copied server entry into the `mcpServers` object
  in `~/.claude.json` or a project’s `.mcp.json`. Keep your other entries.
- For OpenCode, choose the installed major version. Merge the entry into
  `mcp` for 1.x or `mcp.servers` for 2.x in your OpenCode configuration.
- For Mistral Vibe, add the copied server table to your Vibe `config.toml`.
- For another MCP client, choose **Other MCP client** and use the copied
  command, argument list and environment when adding a local stdio server.

Keep your existing entries when merging configuration.

### Codex Terminal

1. In the client selector, choose **Codex**, then select **Enable and copy
   configuration**.
2. Open `~/.codex/config.toml` in a text editor. If you use `CODEX_HOME`, open
   `config.toml` from that directory. Paste the copied TOML block. If
   `[mcp_servers.spectrochempy_assistant]` is already there, replace that block
   and keep your other settings.
3. Save the file and run `codex mcp list`. Check that
   `spectrochempy_assistant` is listed as `enabled`. The `Auth` column can show
   `Unsupported` for this local stdio connector. It uses no separate MCP login.
4. Start a new Codex Terminal session and try this request.

   > Connect to SpectroChemPy Assistant, open Trial FTIR, and read its study
   > context and the first cells of the notebook.

If the command you use to start Codex differs from the one on your PATH, use
that same executable to run `mcp list`.

### Review a workspace

`get_workspace_diagnostics` checks the current managed workspace's installed
versions, plugin identities and notebook permissions. It reports compatibility
against the Assistant's version ranges. The diagnostic reads local inventory.
`propose_workspace_change` shows a suggestion in Desktop. The researcher can
dismiss it or open Software, Preferences or External agents and make changes
through the usual controls.

### Open and read a study

Load the new MCP configuration in your client. After this one-time setup you can
work from your usual agent. On Desktop, `connect_assistant` can start the app.
Select a workspace in Desktop Home if none is selected.

With a compatible Desktop and panel, the connection includes `active_context`.
Call `get_active_context` to refresh it without opening a tab, reading cell
contents or changing any existing study handle. When the status is `selected`,
the result identifies the selected study, its notebook, the active notebook
and cell (ID, zero-based index and type) and the last saved guide focus.
A study can be selected while its notes are open. In that case the active
notebook and cell are null. Unsaved guide changes may differ from the saved focus.

For a request about the current notebook, check that it is active and use
`open_study` with the returned `study_id` and `selector="id"`. Verify any
target cell by ID in the live notebook. If the panel and tab disagree, or
the selection changes during lookup, refresh and clarify any remaining
ambiguity with the user. On older panels or standalone JupyterLab, choose
the study explicitly. Switching tabs never redirects an existing handle.

Ask the agent to read the study context and the open notebook before working.
`open_study` returns a handle for that study. For ambiguous names, use its exact
ID from `list_studies` with `selector="id"`. `get_study_context` reads the saved
guide steps and source selection. Its `workflow` follows saved guide order and
reports `active_steps` with their zero-based positions and `steps` with the full
saved wording and enabled flags. `focus`
describes the intended step, its guide and its declared prerequisite, when a
panel supports saving a focus. Older panels that save only guides and
steps return `focus: null` and cannot accept focus or occurrence identifiers
in proposals.
`preview_study_workflow` validates an ordered proposal against
`context_revision` and returns the current and proposed guides. Keep existing
occurrences and edited steps in the proposal when they should be preserved.
The preview does not apply changes or run the notebook.

In Assistant Desktop, keep the study notebook selected. With its `open_study`
handle, the agent can send the same full list and revision to
`propose_study_workflow`. Compare both lists in the panel, including disabled
steps, focus, progress and cell links. **Dismiss** keeps the current workflow.
**Apply workflow** replaces the entire list, including any methods or links
omitted from the proposal, and pauses automatic linking. Re-enable it in
**Workflow tools**. The notebook and guide files stay untouched. Each proposal
requires approval even when notebook editing or execution is allowed.

On `busy`, finish editing and select the intended notebook. On
`revision_conflict` or `save_failed`, preserve any local edits and check the
panel's save status before requesting a fresh preview. On
`saved_with_local_edits`, the proposal was saved while the panel changed.
Keep those local edits before reloading. A dismissal or expired review gives
no permission to retry. Standalone JupyterLab supports preview only.

With a handle from `open_study`, set `include_project: true` on
`get_study_context` to see recorded Project trials and decisions. These are
separate from notebook run archives. Use `read_study_project` with kind
`trial` or `decision` to list records. Pass the returned `project_revision`
when following `next_offset` or reading a specific `record_id`. On
`revision_conflict`, refresh the summary before continuing.

A targeted read returns recorded identifiers and evidence fingerprints. For a
decision, it also returns the latest recorded revision, status, selected
option and the trial references for both options. It does not open Project
archives, return raw arrays or researcher text, or check that referenced
archives still exist. Project evidence is available without a kernel and is
excluded from the scoped context used by scientific delegation.

The `methods` list reports the catalogue's declared requirements and execution
status. Check the live kernel before using a method. `nmr_target` still identifies
the selected Bruker acquisition. `read_open_notebook` uses that handle to read
live cells and text outputs, including unsaved edits. Use `read_notebook_cell`
to continue a long cell or read additional text outputs. Switching tabs does not
change a handle. To use a different study in the same conversation, ask the
agent to open it. Different conversations can use different handles at once. Assistant opens one
study at a time, so a second open request can wait for the first to finish.
`read_study_notes` reads the saved Markdown using the same study handle.
Follow `next_offset` for additional text, and start again at offset zero if
`notes_revision` changes. Use JupyterLab to read notes larger than 1 MiB or
unsaved edits in the notes editor. `propose_study_note` takes the saved notes
revision and one step, cell or result reference. Desktop displays a dated entry
labelled **Agent suggestion**. The researcher can copy it for editing, or
dismiss it. If the saved revision has changed, read the notes again before
proposing an entry.

If the agent reports an unverified tab, save any changes, close that tab
and ask the agent to reopen the study. This can happen when a study folder was
replaced while JupyterLab still had the previous notebook open.
If Assistant is restarted or the workspace is stopped, reopen the study to
obtain a new handle.

The connector starts in read-only mode. Use **Disable external connection**
in settings to revoke access. For client configuration details, see the
[Codex MCP documentation](https://learn.chatgpt.com/docs/extend/mcp) and
[Claude Code MCP documentation](https://code.claude.com/docs/en/mcp),
[OpenCode MCP documentation](https://opencode.ai/docs/mcp-servers/) and
[Mistral Vibe MCP documentation](https://docs.mistral.ai/vibe/code/cli/mcp-servers).

### Work in the live notebook

In **Settings → External agents → Notebook permissions**, enable **Edit and save
notebooks** or **Execute cells using the notebook kernel** separately. These
permissions apply to every local client connected to this Assistant profile in
the selected workspace. They reset when Assistant closes. Turning off a
permission prevents new operations. Use JupyterLab to interrupt already running
code if needed. Kernel code can use files and services that your account can access.

For example, ask: “Open Trial FTIR and read the notebook. Add a Markdown cell
after the title that summarizes the goal. Leave the notebook open so I can read
the edit.” Ask separately to execute a particular code cell or save the document.

- `read_open_notebook` and `read_notebook_cell` return a notebook revision.
  Use it and stable cell IDs to insert code or Markdown, update source, or delete
  a cell after confirmation in Assistant. Reread on a revision conflict. Edits use JupyterLab undo.
  Updating source keeps existing outputs, which may have become stale.
- `execute_cell` targets one code cell with its revision and a unique attempt
  ID. If the result is unknown, check again with the original ID and revision.
  A restart or closure can make the old result unavailable. Use a new attempt
  only for a new, explicit execution.
- `get_cell_outputs` returns one retained output with text pagination and a
  size-limited PNG if present. `inspect_kernel` separately lists a bounded
  selection of live SpectroChemPy datasets and models from an idle kernel.
  `lookup_spectrochempy_api` searches a public `scp` name in the study kernel.
  It returns installed versions, kernel provenance, candidate members,
  signatures and short docstrings, or one documented parameter. Static
  candidates can include internal names and partial signatures, and dynamic
  methods may be missing. It runs no notebook cell.
- `save_notebook` uses JupyterLab's document save flow, including manual edits.
  The Desktop-managed Jupyter server checks the disk version when it writes the
  notebook. Restart an already running workspace if the guarded save is
  unavailable after updating Assistant. Resolve disk conflicts in JupyterLab.
  The server coordinates its own contents requests. It detects outside edits
  that finish before its final comparison. It cannot prevent an application
  outside that server from writing between the comparison and the native
  write, so avoid simultaneous edits in other applications.
  JupyterLab's own autosave can save changes before an explicit MCP save.

## Maintaining the reference guides

The reference catalogue is maintained in this Assistant repository under
`src/scpy_installer/assets/workflow_guides/`. Its `catalog.json` is the editable
source for individual guides; `COMMON.md` supplies their shared guidance.
Markdown guide files and the index are generated from that source. Contributors
run `python scripts/render_guides.py`, then `python scripts/validate_guides.py`
from the repository root. No separately maintained catalogue is required.
Updating these references does not replace existing adaptations in studies.

## If the agent cannot see the open notebook

Open the study from the connected client and use its study handle with
`read_open_notebook`. A generic filesystem read can miss unsaved changes in
JupyterLab. Verify which study the client selected before editing or executing.

After updating Assistant, restart any running workspace and reconnect your
client to refresh its tools. If connection fails, verify that the local MCP
connection is enabled and that the client has the configuration from
**Settings → External agents**. Check the workspace log for startup errors.


### Compare archived runs through MCP

After opening a study, a connected agent can use these read-only tools without
running code or requesting notebook edits. Access to the saved study includes
the archived code, plain text and PNG displays even without a shared live tab.

- `list_notebook_runs` lists the newest archives first. Use `scope="workflow"`
  for confirmed notebook ranges or `scope="linked"` for linked PCA displays.
  One execution can contribute to both histories.
- `compare_notebook_runs` accepts two or three distinct run IDs. It matches
  cells by ID and puts changed or missing source first. A partial run may omit
  its inputs. The comparison previews up to 16 cells per run.
- `read_notebook_run` reads a saved cell and one output by zero-based index.
  Use it to inspect full source and plots. Large PNGs may be omitted.

Written calls are syntax extracted from Python source. They may include
unevaluated branches and variables. In a shared session `inspect_kernel`
can report constructor options and defaults of live models. These defaults
do not establish historical parameter values. Check recorded result text,
inputs and masks before recommending an analysis. The live notebook
`execution_record` flags edited cells and downstream cells to rerun.
A recorded count alone cannot establish the state of the kernel.
