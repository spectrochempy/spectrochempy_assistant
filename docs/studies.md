# Studies and external data

In JupyterLab, click the SpectroChemPy logo in the left sidebar, then **New
study**. Enter a title, choose English or French, and optionally select an
external data folder. The configurator also offers New study/Open study.

Each study lives below `workspace/studies/<name>/`:

| File or folder | Purpose |
| --- | --- |
| `<name>.ipynb` | Editable notebook with a version/setup cell, e.g. `nmr2.ipynb` |
| `<name>-study.md` | Context, choices, limitations and history, e.g. `nmr2-study.md` |
| `study.json` | Study identity and language |
| `config.local.json` | Machine-specific external data location; ignored by Git |
| `environment.txt` | Recorded package versions, not a complete environment lock |
| `AGENTS.md` | Study instructions for coding agents |
| `data/` | Local data or a link to the external directory |
| `results/` | Derived outputs |
| `guides/` | Editable guide adaptations created on request |
| `<name>.chat` | Conversation created on demand by **Open study chat** |

Selecting a study in the panel opens or activates its notebook. Other tabs and
unsaved edits remain available. **Open notebook**, **Open study notes** and
**Open data folder** are also available. Names use the study folder's safe slug;
`study.json` records the actual filenames. Existing `analysis.ipynb`/`STUDY.md`
studies remain supported and are not renamed automatically.
The notebook stays concise while the study notes retain the detailed reasoning and
history. Record important changes there; this is not an automatic transcript of
all AI conversations. The starter is a scaffold, not an already completed analysis.

## A conversation for each study

Click **Open study chat** to create or reopen the study's native Jupyter Chat
document in the right sidebar, for example `studies/nmr2/nmr2.chat`. Its notebook
is opened or revealed in the main area so you can read both at once. Each study
starts with a distinct
chat identity and an empty history. Reopening keeps its messages and connector
session metadata; it never copies another study's conversation. Existing global
chats remain available from the Jupyter Chat icon. At startup, a restored general
chat sidebar is replaced by the Assistant panel on the left. Restored study chat
documents move to the right sidebar beside the notebook; other panels and
collapsed sidebars keep their state. The general chat can still be opened manually.
Selecting an existing chat tab also selects its study
in the Assistant panel without closing your other documents.

The optional AI interface must be installed and JupyterLab restarted to enable
this action. Choose an agent/model in the native chat before sending a message.
Opening the document does not submit a message or execute a notebook.

The **AI connector** selector remembers your last explicit connector choice for
this workspace. New chats and browser reloads reuse it; a different choice in an
already-open chat is kept. The first choice is still explicit. A missing connector
is shown as unavailable, without choosing another provider. Selecting the empty
option leaves this chat without a recipient and keeps the remembered default for
future chats. Only the persona name and ID are saved, never account credentials.
Model options and native agent-specific settings remain available under **Model
and agent settings**. Availability is not authentication; use the configurator's
connection flow to sign in, then send a message when ready. No message is sent by
opening a chat or restoring the selection.

**Copy study context** prepares instructions pointing to the selected study's
notebook, notes and agent guidance, in the study's document language. Paste the
context into your chat when needed; copying does not send anything to a model.
It also works for another AI client when Jupyter Chat is unavailable. Attach or
save documents explicitly when your agent needs their current contents.

The experimental small local model has been withdrawn; use an installed AI
connector for assistance.

## Keep data outside the workspace

Choose the external directory when creating a study. Data are not copied.
In JupyterLab, **Browse...** displays a folder browser inside the creation dialog.
Navigate with double-click, **Open selected folder**, **Up**, **Home**, or an absolute path and **Go**, then
choose **Use this folder**. **Cancel browsing** keeps the previous data entry.
It browses directories accessible to the Jupyter server account, including
outside the workspace; it does not display measurement contents. For a remote
Jupyter server these are server folders, not folders on the browser's computer.
Windows paths and network locations can also be entered directly.
Linux/macOS use a directory symlink; Windows uses a local directory junction.
The linked `data/` appears in JupyterLab's file explorer when accessible. A
network location or an unavailable link facility can instead be recorded with
**no data link**; use the stored location in notebook code. A path-only mapping
does not create an explorer entry. Windows behavior still needs native validation.

A link is live access to original data, not a backup or read-only protection.
Treat original measurements as immutable and write derived data under results/.
If the data are on removable storage, mount it before opening the study. When
sharing, provide the data separately and configure the local mapping on the new
machine. Relative notebook paths can use `data/...` when a link is available;
absolute private machine mappings should not be embedded in shared notebooks.

Existing study names and unsafe locations are refused. Software uninstall and
software restore points preserve study files and external data; they do not
replace a separate backup of your research.

When a study conversation is visible, selecting another study or activating one
of its documents also reveals that study's own conversation. Each chat keeps its
history, draft and agent session; no message or context is copied between them.
Selecting another study chat reveals its matching notebook. A collapsed chat
sidebar or another sidebar panel stays untouched. While switching, chat inputs
are temporarily paused so a delayed opening cannot send to the previous study.

When you change study, tabs belonging to other studies are closed. General
workspace documents and reference guides stay open. If a file has unsaved edits,
review the list and choose **Save and switch**, **Keep tabs open**, or **Cancel**.
Keeping tabs open switches studies without closing or saving them; cancellation
returns to the previous study. Saving must succeed before the edited tabs close.
Modified data-folder files, read-only files and conflicting edited views of one
file require manual resolution; you can keep their tabs open or cancel instead.

Other studies' chat tabs disappear, while their conversations, agent identities
and unsent drafts remain available when you reopen the study chat. Changing study
does not send a message or delete study files.

## Use selected data in a notebook

Select one file or folder in JupyterLab's file browser, then choose **Use selected
data...** in the Assistant. The dialog identifies the target study and notebook;
for external data not shown in the explorer, enter an absolute path on the Jupyter
server instead. Preview the cells, choose a reading option and confirm **Add cells**.
The default inserts the path only. Recognized single-file spectra and Bruker
`fid`/`ser` with adjacent `acqus` offer explicit reader templates when the required
package is installed. A filename match is not a scientific validation of its contents.

Two cells are appended to the live notebook without running or saving them.
Existing cells, results and unsaved edits remain intact. Review the path and
reader parameters, then run and save when ready. Paths within the study's data
folder use its `config.local.json` mapping, including external data; other paths
are relative to the study where possible. Run the kernel from the study folder.
No measurement is copied, modified or processed by the button. Selecting new
data appends new cells rather than replacing an earlier import or its results.

New-study data folders are prefilled from the installed environment's
`scp.preferences.datadir`. Browse or enter another folder to override it, or
clear the field for a local empty data folder. Existing studies retain their
own data configuration.
