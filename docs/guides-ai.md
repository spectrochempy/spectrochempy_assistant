# Guides and optional AI

## Activate complementary guides

Expand **Guides & examples** in the SpectroChemPy Assistant panel, then click
**Change guide…**. In the dialog, select General,
NMR or IRIS, choose a guide and click **Use as context**. Activate several guides
for successive operations. The dialog’s **Active context & steps** section lists them in order.
Expand a guide to edit, add, remove, reorder or disable its treatment steps.
Active guides, their order, edited/enabled steps and the selected source are saved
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

For the first NMR workflow, activate **Open and display an NMR FID or processed
spectrum**, then **Turn a FID into a 1D NMR spectrum**. Select the acquisition in
the file browser. A single selected data item is included automatically; selecting
a notebook, chat or guide document does not replace the last data selection.
Before each message, the notebook kernel is inspected automatically without loading
or transforming data. A unique NDDataset matching the selected file or folder is
selected automatically, including sources reached through study data links. If
several datasets match, their names and summaries accompany the request without
opening a dialog or choosing one arbitrarily. The agent asks only if the requested
computation requires a choice that cannot safely be inferred. Explanations and API
questions do not require a dataset choice.
A folder can match several acquisitions or a series. If none match, the source
is supplied as data to load. **Change…** in **Active context & steps** remains available for an explicit
choice through a dialog, including readers that do not retain source paths. Choices are invalidated
when the source, kernel or live object changes.

Active guides are reference context rather than instructions to repeat finished
work. A question about the API does not request notebook execution or validation.
For a requested reproducibility check, prefer a separate validation kernel. The
agent must not restart the working kernel merely to finish a guide; if that
restart is necessary, it needs explicit authorization. A check that was not run
must be reported as such, rather than claiming fresh-kernel reproducibility.

In managed study chats, send an ordinary short request, such as "Display the FID"
or "Now transform it". The originating browser supplies the selected dataset,
active guides, edited steps and live kernel identity. The managed persona router
attaches this context to the request sent to the agent without filling the chat
input or replacing the stored user message. The same context is available through
**get_active_study_context** on the existing Jupyter MCP server. The tool refuses
calls without a managed study-chat identity rather than broadcasting to other tabs.
If context cannot be retrieved, the model request is not sent and the chat explains
what to fix. Custom persona-manager configurations are preserved; their own routing
must implement context attachment if the managed router is not used.

The agent must inspect the notebook and verify source, raw/processed domain,
coordinates and import options before reusing a FID. A restarted kernel invalidates
remembered objects. Changing processing settings should recompute the affected
spectrum from the preserved raw FID, rather than importing again or processing an
already transformed spectrum. Editable steps are instructions, not an execution
ledger or an automatic dependency engine. Selecting a guide or file does not run
an analysis. Notebook Markdown is minimal unless more explanation is requested.

**Open guide** opens the read-only reference. **Copy request** remains available
for external chat clients. **Adapt in study** optionally creates an editable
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

In Desktop, open **Settings → AI connectors → Connect from an external agent**.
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

### Open and read a study

Load the new MCP configuration in your client. After this one-time setup you can
work from the agent without using chat inside Assistant. Ask it to connect to
Assistant and open a study by name. The `connect_assistant` tool can start
Desktop if it is closed. Select a workspace in Desktop Home if none is selected.

Ask the agent to read the study context and the open notebook before working.
`open_study` returns a handle for that study. For ambiguous names, use its exact
ID from `list_studies` with `selector="id"`. `get_study_context` reads the saved
guide steps and source selection. `read_open_notebook` uses that handle to read
live cells and text outputs, including unsaved edits. Use `read_notebook_cell`
to continue a long cell or read additional text outputs. Switching tabs does not
change a handle. To use a different study in the same conversation, ask the
agent to open it. Different conversations can use different handles at once. Assistant opens one
study at a time, so a second open request can wait for the first to finish.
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

In **Settings → AI connectors → Notebook permissions**, enable **Edit and save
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
- `save_notebook` uses JupyterLab's document save flow, including manual edits.
  The Desktop-managed Jupyter server checks the disk version when it writes the
  notebook. Restart an already running workspace if the guarded save is
  unavailable after updating Assistant. Resolve disk conflicts in JupyterLab.
  The server coordinates its own contents requests. It detects outside edits
  that finish before its final comparison. It cannot prevent an application
  outside that server from writing between the comparison and the native
  write, so avoid simultaneous edits in other applications.
  JupyterLab's own autosave can save changes before an explicit MCP save.

## Connect an AI agent

1. In workspace management, click **Install AI connectors...** and choose the
   connectors you want: Codex, Claude Code, Mistral Vibe and/or OpenCode.
2. Wait for installation, then click **Connect your AI...**.
3. Select an installed connector and use **Sign in** to open its own terminal
   authentication flow. If no terminal can be opened, copy the offered command.
4. Use **Check local connector** to verify its local executable. This checks the
   command/version; it does not prove account access or a successful model call.
5. Reopen JupyterLab after changing its extensions. Select the corresponding
   agent/persona in the installed AI interface, then activate guides and send your request.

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

## Maintaining the reference guides

The reference catalogue is maintained in this Assistant repository under
`src/scpy_installer/assets/workflow_guides/`. Its `catalog.json` is the editable
source for individual guides; `COMMON.md` supplies their shared guidance.
Markdown guide files and the index are generated from that source. Contributors
run `python scripts/render_guides.py`, then `python scripts/validate_guides.py`
from the repository root. No separately maintained catalogue is required.
Updating these references does not replace existing adaptations in studies.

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

## AI settings and a compact panel

**Configure AI…** in the panel footer (or in the **Study chat** menu) opens **Home → Settings → AI connectors** in
Desktop. The Jupyternaut section installs the optional AI interface separately
from external agent connectors and opens its native settings in Lab, even before
a first study exists. Configure the provider/model there; an external connector
is not required. In browser-only Lab, **Configure AI…** opens the same native
Jupyternaut settings when installed. No model request is sent by these actions.

The **Study chat** menu in the panel footer appears when an external connector is installed,
Jupyternaut has model configuration, or an AI persona was explicitly remembered.
This is not an authentication or inference check. Select the intended persona and
model in chat before sending. With an unconfigured AI interface, settings remain
available without a prominent empty chat button. The command palette’s **Set up study chat** action
opens the native persona/model picker explicitly when you need to choose a
built-in Jupyternaut model for the first time. **Study chat → Hide side panel** collapses the
right sidebar without discarding its conversation or unsent draft.
