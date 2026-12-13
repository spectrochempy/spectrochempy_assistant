# SpectroChemPy Assistant user guide

SpectroChemPy Assistant prepares a scientific workspace and helps you organize
studies in JupyterLab. The application manages software and configuration;
the JupyterLab extension keeps the current study, data and guides together. This is an experimental interface under active development.

## Start in Assistant Home

Choose an existing installed workspace or create a new one. A workspace contains
its own Python environment, SpectroChemPy and JupyterLab. Scientific plugins and
AI are optional. Creating or opening a study does not require an AI account.

**Workspaces…** offers **New workspace…**, **Open existing workspace…** and
**Create from current configuration…**. Creation remains available when a
workspace is selected; you do not have to stop it first. The configuration
preview lists software channels, plugins and scientific preferences
before you choose a separate new/empty destination and install. Channels are
resolved again; this reinstalls software rather than copying the environment.

The new workspace reuses the data-folder reference and CSV preference. Original
measurements, studies, notebooks, conversations, server state and agent
credentials stay in their original workspace. Missing local plugin sources
or an unrecognized source block configuration reuse. You can still create with
defaults. Refresh the preview if the source settings have changed.

**Stop JupyterLab…** stops the selected workspace's server using the save choice;
it does not deselect or remove the workspace. An already stopped server is
reported explicitly, and the final action message remains visible after refresh.

Use **Settings** to manage software, scientific preferences, external agents and
software recovery. **Home** in the JupyterLab panel returns directly to this
welcome screen in Assistant Desktop; open notebooks remain available.
In a browser-only JupyterLab session there is no Desktop Home button.

The **Help & resources** card on Home provides **Assistant user guide** for this
application and **SpectroChemPy docs** for scientific methods. The user guide is
included with the application and remains available before choosing an installed
workspace, including without a network connection.
**What's new** is also included offline, starting with the concise feature
overview for this build. The application and Lab Help menus offer the same page.

On first launch the application uses about 80% of your screen's available work
area, with minimum usable dimensions. It remembers your resized window on normal
close and fits it back on screen if your display setup changes. Home groups Start
and Recent studies on the left, and Help and workspace controls on the right.
Long lists scroll while operation status and details remain accessible below.

## Create or open a study

From Home, choose **New study** or open an existing study. Give it a title and
choose the language of its notebook and notes. You can choose an existing data
folder instead of copying measurements into the workspace.

A study keeps a notebook, separate study notes, data references and results.
New notebooks start with a title and a SpectroChemPy import. They do not run a
scientific treatment automatically. The application opens the notebook in Lab.

In the left Assistant panel, **Current study** selects the study and reveals its
notebook. **Study notes** opens its context, decisions and construction history.
If another study has modified documents, choose **Save and switch**, **Keep tabs
open**, or **Cancel** when prompted. A failed save keeps the document open.

In browser-only Lab, open the command palette with **View → Activate Command
Palette** and search for **New SpectroChemPy study**. Other occasional study
commands are also available there.

## Select data

**Browse data…** opens the study's folder in the native file browser. Select a
file or an acquisition folder there to include it in the study context. The panel shows the selected name; hover over it for the full path.
Selecting data does not load it, append notebook cells, or run a computation.

Original measurements can remain outside the workspace. A data link is access
to the originals, not a copy or read-only protection. Keep original measurements
and work on processing copies. If a folder is unavailable, check its disk,
network location or link before asking for analysis.

**Settings → Preferences** changes the default data folder and CSV separator for
new kernels. Existing studies retain their paths and running kernels retain
their current preferences.

## Use guides

Under **Workflow**, choose **+ Add method…**, select a method and click
**Add to workflow**. For example, add **PCA**, then **PLS**. You can repeat a
method with independent steps or choose **Custom step…** to describe your own
operation. A study can contain up to eight methods. The workflow is optional.

Select a step to see guidance and its linked trials. New trials saved while
the step is current refer to it. Selecting a step runs no cells. Set its
status to **Done** or **Skipped** yourself, or choose **To do** to reset it.
**Next step** moves within the method. **Deselect step** clears the current
selection. Both keep your marks. Editing a step’s text resets its mark.
These marks are reminders for the researcher, independent of scientific validation.

In the study notebook, select a code or Markdown cell, choose a workflow
step and click **Link current cell**. You can link several cells to a step,
including a note explaining your choice. **Go to cell** returns to the cell
even after you move it. Selecting a linked cell offers **Show step**.
**Unlink** removes the bookmark and keeps the cell.

For common calls such as `pca.fit(X)`, the panel can suggest **Add & link**
or **Link**. **Suggested steps** lists recognized calls in notebook order.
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
or add steps. **Open guide** displays the reference. **Adapt in study** opens
a study copy shared by occurrences of that method. **Change…** under **Active context** selects a dataset already loaded in the kernel.

Guide choices, edited steps and the selected source are saved with the study.
A guide being available, or its sources having been checked, is not scientific
validation. Review the method and results for your experiment.

## Keep datasets between sessions

Open **Project → + Save datasets…** and select one or more live datasets.
For example, select the concentrations and spectra together and name the group
**MCR-ALS · 3 components**. **Save copies** writes one complete project revision
under `results/`. Earlier revisions remain on disk. Large projects can consume
substantial storage and memory. Saving a dataset leaves the notebook unchanged.

After reopening the study, **Load** verifies the saved file and creates a fresh
variable in the notebook kernel. The panel reports its name. Check the source
and processing before using it. A saved focus records the selected step at save
time. It does not establish which calculation produced the data.

Use an idle kernel with SpectroChemPy and the Assistant bridge installed in the
same environment. The project is optional. Only load studies you trust.

Select **Record a trial** to keep a record of this save. You can identify
previously saved inputs, describe the parameters and record an observation.
These declarations are stored in the study's `study.json`.

If **Include matching diagnostics** appears, review the source variable and
check the results you want to keep. For example, after fitting PCA, assign
`scores = pca.scores`, keep `pca` in the kernel and select `scores` for the
trial. The panel can show the explained variance for each component.
It compares saved candidates with live outputs by values, axes, units and mask.
A match can have several possible sources. Only checked matches are recorded,
and the kernel checks them again when saving. If the result changed, reopen
the dialog. No fit or evaluation runs during inspection.

**Link cells to this trial** offers a possible processing history for each
selected dataset. For example, `C · [2] → [4] → [7]` lists three executions
that may have contributed to `C`. The order follows the kernel, even if you
rearranged the notebook. A later plot or an unrelated assignment is skipped.

The Assistant examines up to 100 recent IPython inputs in the current session.
It follows direct Python assignments and calls such as `model.fit(X)` before
`C = model.C`. A new assignment replaces the previous binding for subsequent
uses. Each proposed execution must match one open notebook cell by number
and code hash, with no displayed error. If a required cell was edited, removed
or re-executed, the link may be unavailable. Saving without links still works.

When you use **Load** to restore a Project dataset and use it in a calculation,
the input list shows which outputs may depend on it. Selecting **Link cells to
this trial** also selects those inputs. Uncheck any you want to exclude.
Manual input choices remain available. For example, after a kernel restart,
load `run_001/St`, calculate `corrected = restored_run_001_St.copy()` in a new
cell and save `corrected` as a trial. The trial can refer back to the exact
saved key and the trial that produced it, even if a different run saved
identical values.

The link requires a restore in the current kernel and the same study. The
Assistant checks that the original restored variable still points to the same
dataset with the same fingerprint. A new kernel needs a fresh **Load**.
Previously confirmed links remain in the study.

Review the list before accepting. The history can be incomplete, especially
with restored variables, branching, aliases, in-place changes or custom functions.
A link records the researcher's choice, without certifying a successful run.
The study stores each output's ordered cell IDs, execution numbers and SHA-256
digests of the code without trailing line feeds. No source code is copied.
If a linked cell changes during review, reopen the dialog and check again.

To review an entry,
choose **View trial…** under **Project** or the trial name under its workflow
method. **Add to study notes** appends the reviewed entry in the live editor.
JupyterLab autosave applies.

## Explore trial history

After recording a trial, open **Project → Trial history…**. Read the arrows
from left to right. A saved input can lead to several trials, and one trial
can combine results from several earlier trials. Numbers follow the order in
which trials were recorded. A solid line marks a restored input confirmed
during the save. A dashed line marks a manually declared input. Neither
establishes scientific validity.

Select a trial to see its parameters, observations and saved results. Select
an input or a later trial in the details to follow a branch. If a link cannot
be verified against the Project index, the graph reports the missing link.
Browsing the graph does not run code or save changes.

Choose **Load** beside a result to restore a verified copy in the study
notebook. Run a new calculation and record another trial to explore a different
branch. The earlier trial stays intact.

## Compare trials and record a decision

Open **Project → Trial history…**, select a trial and use **Compare with…**.
The table highlights differences in the recorded workflow, inputs, parameters,
results, diagnostics and observations. It uses saved metadata without loading
datasets or running notebook cells. An input may be declared manually in one
trial and linked to a restored dataset in the other. Check the original data,
preprocessing and validation split before interpreting differences.

For new trials, you can enter **Reported diagnostics (optional)** when saving. Record
units and how you measured the error. For MCR-ALS, distinguish the stopping
criterion from the reconstruction error. The comparison never infers a metric
from a comment. Output fingerprints compare recorded content, including axes
and masks. Equal shapes alone do not mean equal spectra.

1. Choose **Record decision…**, describe the question and name both options.
2. Select **Retain**, enter your name, scope and rationale, and note pending
   checks. Leave the choice provisional or mark it confirmed. The status
   reflects the author's assessment.
3. **Save decision** appends a revision to the study. **Cancel** discards the
   form. Closing the window also discards unsaved edits.
4. Return to the graph and select either trial to reopen the decision. Use
   **Revise…** to change the selection or justification while preserving the
   original pair and previous revisions. A new revision starts provisional.
5. Under **Preview journal entry**, choose **Add to study notes** to append
   that revision to the open notes. JupyterLab autosave applies.

**ASTRA mapping** previews only the option definitions and the selection for
one decision. It does not publish an analysis or execute a recipe.

## Use an external agent

In Desktop, open **Settings → External agents** to copy the local MCP
configuration. Add it to the agent you use and ask that client to open a study.
The connection offers read-only access by default. Editing, saving and
execution can be allowed separately in the workspace.
[Configure an external agent](guides-ai.md#use-an-external-agent-through-mcp)

The panel works with or without an external agent. Use **Copy study context**
to share the selected source, guide steps and notebook location explicitly.
Existing conversation files, unsent draft recovery records and provider
configuration from earlier versions stay in their original locations.

## Update and restart safely

Open **Updates** from Home or Settings to review application and workspace
updates separately. Checks run at startup and periodically (about every six
hours while Assistant is open) when enabled. An **Updates available** button
signals available versions; network failures stay visible on the Updates page
rather than claiming everything is up to date. No check downloads or installs
software. Disable checks or change Assistant prerelease inclusion with **Save
notification preferences**. Checks contact GitHub for Assistant releases and
PyPI or official GitHub repositories for the selected scientific channels.

For **Assistant application**, choose **Download update**, then **Open installer
and quit…** when ready. The download must match the release's SHA-256 checksum
and this machine's OS/architecture. Draft releases, older releases and incompatible
assets cannot be installed by this flow. The application asks before quitting;
running workspaces use the existing save/manual/cancel and safe-stop protocol.
The system installer then asks you to complete installation (Linux package
manager, Windows installer or macOS disk image). Workspace environments and
research files are not replaced with the application. This is a full installer
handoff, not an unattended or incremental updater. The installers remain unsigned.

During private trials, release checks and downloads can use an existing GitHub
CLI sign-in with access to the repository. Assistant neither installs GitHub CLI
nor stores or displays a GitHub token. If access or connectivity is missing,
the application section explains the failure; workspace checks can still succeed.
Draft prereleases do not generate notifications until published in the repository.

For **Workspace software**, check and select the available components, then use
**Install selected workspace updates…**. Each component keeps its Stable, RC or
Latest policy and the existing transactional update and restore-point behavior.
Pinned versions, source switches and downgrades remain explicit choices under
Software; they are not advertised as newer updates. Other installed plugins
retain individual **Update…** controls under Software. Desktop now checks Latest in the background
and waits for your confirmation before installing it. When general checks are
off, **Software** can still request a separate Latest check on startup.

Software changes that need a restart offer **Save and continue**, **I have saved - continue**, or **Cancel**. Busy computations can block restarting.
Cancellation leaves the change unapplied. Keep the explicit choice rather than
closing browser tabs or killing processes to get around a blocked restart.

Software restore points apply to the environment and configuration. Study
notebooks, results and original data are kept outside software rollback. Read
the affected workspace and the confirmation before uninstalling software.

## Find help

Use **Help → SpectroChemPy Assistant user guide** to reopen this page in Lab or
the application, including when you are offline. Use the other Help entries for
scientific documentation and examples:

- [SpectroChemPy documentation](https://www.spectrochempy.fr/)
- [SpectroChemPy gallery](https://www.spectrochempy.fr/latest/gettingstarted/examples/index.html)
- [NMR documentation](https://nmr.spectrochempy.fr/)

Scientific readers, processing methods and parameters belong to the scientific
package documentation. This guide describes the application and extension.

If an external agent cannot connect, check the MCP configuration in that client.
If the panel reports a context save failure or a newer edit in another window, resolve it before replacing that
context. No guide or model response alone proves that a notebook was executed.

## File browser height and JupyterLab layout

In the compact sidebar, the files section stays open and the secondary
sessions, tabs and layout sections start collapsed. Expand them only when
needed; their native headers and split handles remain usable. Your own
expansions are kept during the session rather than reset each time you browse.

**JupyterLab layout** (for example **default**) refers to the saved arrangement
of tabs and panels. It is separate from the Assistant workspace containing
Python, scientific packages and studies. Selecting or renaming a Lab layout
does not create another scientific environment or copy your measurements.

## Further references

After the SpectroChemPy links, Help groups the online references under
**Complementary libraries**: the official Python, NumPy, SciPy and Matplotlib
documentation. Under **Getting started**, you can open a Markdown tutorial or
[Python Programming and Numerical Methods](https://pythonnumericalmethods.studentorg.berkeley.edu/notebooks/Index.html),
a notebook-based introduction for engineers and scientists. These references
open in a reusable JupyterLab tab, with **Open in browser** as an explicit option.
Matplotlib currently prevents embedding. Its Lab tab explains how to open it
through the application window's Help menu (inside Assistant Desktop) or in your
browser. No external browser opens automatically. Your Assistant
workspace already provides Python and JupyterLab; skip the tutorial's
installation chapters when using that environment.

Long Assistant operations show a progress cursor and an activity indicator
with a status message. Wait for completion or follow the available cancellation
controls; the cursor returns to normal after completion, cancellation or failure.
