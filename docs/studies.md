# Studies and external data

In JupyterLab, click the SpectroChemPy logo in the left sidebar, then **New
study**. Enter a title, choose English or French, and optionally select an
external data folder. The configurator also offers New study/Open study.

Each study lives below `workspace/studies/<name>/`:

| File or folder | Purpose |
| --- | --- |
| `analysis.ipynb` | Editable notebook with a version/setup cell |
| `STUDY.md` | Context, choices, limitations and construction history |
| `study.json` | Study identity and language |
| `config.local.json` | Machine-specific external data location; ignored by Git |
| `environment.txt` | Recorded package versions, not a complete environment lock |
| `AGENTS.md` | Study instructions for coding agents |
| `data/` | Local data or a link to the external directory |
| `results/` | Derived outputs |
| `guides/` | Editable guide adaptations created on request |

Use **Open notebook**, **Open study notes** and **Open data folder** in the panel.
The notebook stays concise while STUDY.md retains the detailed reasoning and
history. Record important changes there; this is not an automatic transcript of
all AI conversations. The starter is a scaffold, not an already completed analysis.

## Keep data outside the workspace

Choose the external directory when creating a study. Data are not copied.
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
