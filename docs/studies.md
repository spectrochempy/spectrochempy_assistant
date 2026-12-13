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
| `<name>.chat` | Archived conversation from earlier releases, when present |

Selecting a study in the panel opens or activates its notebook. Other tabs and
unsaved edits remain available. **Open notebook**, **Open study notes** and
**Browse data** are also available. Names use the study folder's safe slug;
`study.json` records the actual filenames. Existing `analysis.ipynb`/`STUDY.md`
studies remain supported and are not renamed automatically.
The notebook stays concise while the study notes retain the detailed reasoning and
history. Record important changes there; this is not an automatic transcript of
all AI conversations. The starter is a scaffold, not an already completed analysis.

## Share the study context

Use **Copy study context** in the command palette or under **Change guide… →
More…**. It copies links to the study notebook and notes, the study language,
the saved source, and the active guides and steps. For a selected Bruker
acquisition with the NMR plugin available, it also identifies the acquisition
target. Copying sends nothing to an agent. In Desktop an external MCP client
can request that study directly. See [the agent setup guide](guides-ai.md).

Conversations and draft records from earlier releases remain in their original
locations. See [maintenance and recovery](management.md).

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

When you change study, tabs belonging to other studies are closed. General
workspace documents and reference guides stay open. If a file has unsaved edits,
review the list and choose **Save and switch**, **Keep tabs open**, or **Cancel**.
Keeping tabs open switches studies without closing or saving them; cancellation
returns to the previous study. Saving must succeed before the edited tabs close.
Modified data-folder files, read-only files and conflicting edited views of one
file require manual resolution; you can keep their tabs open or cancel instead.

## Select data for the study

Click **Browse data** and select a file or acquisition folder in JupyterLab's
file browser. The selection becomes part of the study's saved context. It does
not add, run or save notebook cells. See [active guide and dataset context](guides-ai.md).

A new study notebook contains only its title and `import spectrochempy as scp`.
Reading cells are created for the selected source and actual format, rather than
starting with a placeholder reader. Prefer a path relative to the notebook, such
as `data/cadmium/100/`. The `data/` link can point to external originals. For an
external folder without a study link, the assistant can inspect the internal
mapping and use an explicit accessible path. The notebook does not need JSON
parsing boilerplate. Run its kernel from the study folder.

Use **Change…** next to the dataset in **Active context & steps** to choose an
object already loaded in the kernel. Existing notebooks and their cells remain
available under their original names.

New-study data folders are prefilled from the installed environment's
`scp.preferences.datadir`. Browse or enter another folder to override it, or
clear the field for a local empty data folder. Existing studies retain their
own data configuration.
