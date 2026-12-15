# Studies and external data

In JupyterLab, open **SpectroChemPy Assistant** from the left sidebar. Choose
an existing study to reveal its notebook. **Study notes** opens its separate
context and history; **Browse data** reveals the data folder. Use **+ Add method…**
under **Workflow** to combine methods and custom steps. Expand a method to
select the step you want to focus on. Use **+ New study…** for a blank notebook or a gallery example.
**Refresh list** reloads available studies without switching notebooks.
**Delete study…** requires confirmation. **Reset workflow…** is in the Workflow tab.
The command palette offers **New SpectroChemPy study** in browser-only Lab.

In Assistant Desktop, **Home** returns directly to the existing welcome screen,
retaining the Lab view and its open documents. It does not open a second Home tab
inside Lab. The Home button is omitted in browser-only JupyterLab.

To create a study, enter a title, choose English or French, and optionally select
an external data folder. Desktop Home also offers **New study** and **Open study…**.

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
| `study.json` | Study identity, language and optional native project index |
| `config.local.json` | Machine-specific external data location; ignored by Git |
| `assistant-context.local.json` | Automatically saved active guides, edited steps and selected source |
| `variants-<cell-id>.local.json` | Previous and proposed source for explicit code edits |
| `history/before-run-*.ipynb` | Separate copies of the live notebook before confirmed workflow runs, including unsaved edits and outputs |
| `workflow-runs.local.json` | All cell sources and order (up to 4096 cells), plus displays from up to 256 executed cells. Up to 30 recent runs and 16 MB total. The oldest runs expire first. |
| `runs-<cell-id>.local.json` | Assisted PCA snapshots with source, execution counts, plain text and PNGs, up to 30 runs and 16 MB per fit cell |
| `environment.txt` | Recorded package versions, not a complete environment lock |
| `AGENTS.md` | Study instructions for coding agents |
| `data/` | Local data or a link to the external directory |
| `results/` | Derived outputs |
| `results/run-<revision>.json` | Independent copy of the run selected for a trial. Keep it alongside the native project and study index. |
| `guides/` | Editable guide adaptations created on request |

Selecting a study in the panel opens or activates its notebook. Other tabs and
unsaved edits remain available. **Open notebook**, **Study notes** and
**Browse data** are also available. Names use the study folder's safe slug;
`study.json` records the actual filenames. Existing `analysis.ipynb`/`STUDY.md`
studies remain supported and are not renamed automatically.
Keep the notebook concise. Use **Study notes** to record important changes,
observations and scientific decisions as you work.

## Reopen saved datasets

The **Workflow** view organizes intended steps. The **Project** view lists
snapshots explicitly saved from the study notebook. Select multiple datasets or
enter a group name to store them in a native subproject. Groups have distinct
keys even when their labels match. For example, access the first group's
concentrations with `project["run_001/C"]` and its label with
`project["run_001"].meta.label`. A single unnamed dataset keeps a flat key.
If a selected variable has been replaced, the entire save is rejected.

Each save adds independent copies to a new cumulative `results/project-<revision>.pscp` file. The previous
file remains available. The project index in `study.json` identifies the latest
revision, its SHA-256 digest and dataset keys. Repeated saves of the same
variable get different keys. Keep the index and referenced file together.

**Load** checks the archive and dataset fingerprints, then creates a new
variable. It never replaces an existing variable. A missing or changed file
blocks loading and appending. Recover the matching revision before retrying.
Notes and notebooks remain accessible. The checks detect accidental changes
and cannot authenticate a study supplied by someone else.

To open a trusted revision independently, use `scp.Project.load(path)` with
the file path shown in the panel. Retrieve a dataset by its displayed key,
for example `project["v001_X"]`. The archive contains datasets. Fitted models,
figures, the workflow and the journal stay outside it. Record the producing
cells, source and processing decisions in the notebook and study notes.

For timezone-aware acquisition labels, the snapshot stores the timestamp in
UTC and the study index keeps its original numeric offset. **Load** restores
the offset. When reading the native file alone, an affected SpectroChemPy
version may display those UTC dates without a timezone marker.

## Record a trial

When saving, **Include trial details** links a snapshot to the selected workflow
method and step, if any. Select only project inputs actually used. The declared
inputs, parameters and observations are stored in `study.json`, along with the
dataset fingerprints, original project path and revision, time of saving and
SpectroChemPy version. Review this file before sharing it. These records
describe a save and the researcher's declarations. They do not reconstruct
which cells ran or verify the scientific interpretation.

Open **View trial…** in **Project** to review the saved record even if the
method has since been removed. The captured step text stays with the trial.
**Add to study notes** appends to the current editor buffer without requesting
a file save. The trial marker in Markdown prevents a second insertion while
it remains in the notes. Later edits to the notes leave the snapshot intact.

## Matched diagnostics

When recording a trial, keep the fitted model or its named result in the
kernel. Check the source of each proposed match before including it. A match
identifies equivalent data at inspection time. It cannot prove which execution
produced them or whether the model is appropriate.

| Source | What can be recorded |
| --- | --- |
| MCR-ALS | Components, iteration count, returned iteration, convergence and stopping reason when available, residual and reconstruction diagnostics |
| PCA | Component count and explained variance ratio in the units provided by the result |
| PLS regression fit | Component count, feature count and iterations |
| Cross-validation | Global metrics in target order, valid counts and number of folds for out-of-fold predictions or residuals |
| Pipeline evaluation | Requested metrics in target order and valid counts for predictions or residuals |
| Structured phase history | Last recorded `pk` correction and its axis, independent of any assessment of phase quality |

For regression, keep the result of `scp.cross_validate` or `pipeline.evaluate`
and assign its predictions or residuals to a dataset variable. An ordinary
prediction alone cannot supply RMSECV or RMSEP. Undefined values retain their
position. Vectors longer than 64 values are omitted. Confirm target order,
units and sample splits before comparing metrics.

The trial records approved matches in `result_diagnostics` in `study.json`.
Manual diagnostics remain separate. Existing trials are unchanged. Neither
model objects nor executable code are added to the archive.

## Decisions and evidence

Each entry in `project.decisions` in `study.json` is one revision. The
decision ID stays stable. Two named options refer to distinct trial IDs,
each with its own archive digest and input and output fingerprints. The
selection, justification, author, scope, status and pending checks belong to
that revision. A decision does not rewrite a trial, the notebook or a Project
archive. A concurrent change to the Project index requires a refresh.

The experimental ASTRA 0.1.0rc3 preview maps the question and options to an
analysis decision keyed by its ID. It maps the selected option to one entry
in a universe's decision map. An unselected option remains available. The
author's justification for choosing an option is distinct from ASTRA's
rationale for defining the decision. No complete universe, recipe or scientific
conclusion is inferred. Repeated trials need not represent different options.

## Share the study context

Use **Copy study context** in the command palette or **Copy context for an agent** under **Active context**. It copies links to the study notebook and notes, the study language,
the saved source, and the active guides and steps. For a selected Bruker
acquisition with the NMR plugin available, it also identifies the acquisition
target. Copying sends nothing to an agent. In Desktop an external MCP client
can request that study directly. See [the agent setup guide](guides-ai.md).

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

Click **Browse data…** and choose **Study data** or **Default folder**.
Select a file or acquisition folder. The selection becomes part of the study's saved context. It does
not add, run or save notebook cells. See [active guide and dataset context](guides-ai.md).

A new study notebook contains only its title and `import spectrochempy as scp`.
Reading cells are created for the selected source and actual format, rather than
starting with a placeholder reader. Prefer a path relative to the notebook, such
as `data/cadmium/100/`. The `data/` link can point to external originals. For an
external folder without a study link, the assistant can inspect the internal
mapping and use an explicit accessible path. The notebook does not need JSON
parsing boilerplate. Run its kernel from the study folder.

Use **Change…** next to the dataset under **Active context** to choose an
object already loaded in the kernel. Existing notebooks and their cells remain
available under their original names.

New-study data folders are prefilled from the installed environment's
`scp.preferences.datadir`. Browse or enter another folder to override it, or
clear the field for a local empty data folder. Existing studies retain their
own data configuration.
