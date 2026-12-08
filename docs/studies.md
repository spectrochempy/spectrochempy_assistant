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

Selecting a study in the panel opens or activates its notebook. Other tabs and
unsaved edits remain available. **Open notebook**, **Open study notes** and
**Open data folder** are also available. Names use the study folder's safe slug;
`study.json` records the actual filenames. Existing `analysis.ipynb`/`STUDY.md`
studies remain supported and are not renamed automatically.
The notebook stays concise while the study notes retain the detailed reasoning and
history. Record important changes there; this is not an automatic transcript of
all AI conversations. The starter is a scaffold, not an already completed analysis.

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
