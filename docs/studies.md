# Studies and external data

In JupyterLab, open **SpectroChemPy Assistant** from the left sidebar. Choose
an existing study to reveal its notebook. **Study notes** opens its separate
context and history; **Browse data** reveals the data folder. **Guides & examples**
and **Change guide…** keep reference material and occasional actions available without
crowding the notebook. The command palette offers **New SpectroChemPy study**
in browser-only Lab; **Change guide… → More…** also retains study tools.

In Assistant Desktop, **Home** returns directly to the existing welcome screen,
retaining the Lab view and its open documents. It does not open a second Home tab
inside Lab. The Home button is omitted in browser-only JupyterLab.

To create a study, enter a title, choose English or French, and optionally select
an external data folder. The configurator also offers New study/Open study.

Assistant Desktop opens with a compact left sidebar. The file browser includes
the native sections for open tabs and running sessions. Use
**View → Compact Assistant sidebar** to show the full set of panels or return to
the compact layout. In a regular JupyterLab session, the same option is available
from **View**, with the full sidebar shown by default.

Each study lives below `workspace/studies/<name>/`:

| File or folder | Purpose |
| --- | --- |
| `<name>.ipynb` | Minimal notebook with a title and SpectroChemPy import, e.g. `nmr2.ipynb` |
| `<name>-study.md` | Context, choices, limitations and history, e.g. `nmr2-study.md` |
| `study.json` | Study identity and language |
| `config.local.json` | Machine-specific external data location; ignored by Git |
| `assistant-context.local.json` | Automatically saved active guides, edited steps and selected source |
| `environment.txt` | Recorded package versions, not a complete environment lock |
| `AGENTS.md` | Study instructions for coding agents |
| `data/` | Local data or a link to the external directory |
| `results/` | Derived outputs |
| `guides/` | Editable guide adaptations created on request |
| `<name>.chat` | Conversation created on demand by **Study chat** |

Selecting a study in the panel opens or activates its notebook. Other tabs and
unsaved edits remain available. **Open notebook**, **Open study notes** and
**Browse data** are also available. Names use the study folder's safe slug;
`study.json` records the actual filenames. Existing `analysis.ipynb`/`STUDY.md`
studies remain supported and are not renamed automatically.
The notebook stays concise while the study notes retain the detailed reasoning and
history. Record important changes there; this is not an automatic transcript of
all AI conversations. The starter is a scaffold, not an already completed analysis.

## A conversation for each study

Click **Study chat** to create or reopen the study's native Jupyter Chat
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

## Select data for the conversation

Click **Browse data** and select a file or acquisition folder in JupyterLab's
file browser. This selection accompanies your next managed study-chat message.
The panel does not add, run or save notebook cells. Ask the assistant to display
or process the data; it should inspect the notebook, update an existing loading
cell when appropriate, and reuse a suitable dataset already in the kernel.
See [active guide and dataset context](guides-ai.md).

A new study notebook contains only its title and `import spectrochempy as scp`.
Reading cells are created for the selected source and actual format, rather than
starting with a placeholder reader. Prefer a path relative to the notebook, such
as `data/cadmium/100/`. The `data/` link can point to external originals. For an
external folder without a study link, the assistant can inspect the internal
mapping and use an explicit accessible path. The notebook does not need JSON
parsing boilerplate. Run its kernel from the study folder.

**Change…** next to the dataset in **Active context & steps** overrides automatic
selection with an object already loaded in the kernel. It does not load data.
**Copy study context** is available in the command palette or under
**Change guide… → More…** for other AI clients; managed
study chats receive context automatically. Hover over the desktop controls for
short explanations. Existing notebooks and their cells are never migrated or
rewritten by this scaffold change.

New-study data folders are prefilled from the installed environment's
`scp.preferences.datadir`. Browse or enter another folder to override it, or
clear the field for a local empty data folder. Existing studies retain their
own data configuration.
