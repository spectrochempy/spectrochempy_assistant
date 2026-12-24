# SpectroChemPy Assistant user guide

SpectroChemPy Assistant prepares a scientific workspace and helps you organize
studies in JupyterLab. The application manages software and configuration;
the JupyterLab extension keeps the current study, data and guides together. This is an experimental interface under active development.

## Start in Assistant Home

Choose an existing installed workspace or create a new one. A workspace contains
its own Python environment, SpectroChemPy and JupyterLab. Scientific plugins and
AI are optional. Creating or opening a study does not require an AI account.

In alpha 5, a new Desktop workspace defaults to **RC** under **SpectroChemPy
source**. This installs the newest published release candidate. You can
select **Stable** or choose **Pinned published version** and enter
`1.5.0rc3` to reproduce the recommended alpha 5 setup. Existing workspaces
keep their channels. Creating from the current configuration also preserves
the channel choices.

**Workspaces…** offers **New workspace…**, **Open existing workspace…** and
**Create from current configuration…**. Creation remains available when a
workspace is selected; you do not have to stop it first. The configuration
preview lists software channels, plugins and scientific preferences
before you choose a separate new/empty destination and install. Channels are
resolved again; this reinstalls software rather than copying the environment.

The new workspace reuses the data-folder reference and CSV preference. Original
measurements, studies, notebooks, server state and agent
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

## Test a development build from GitHub

Ask for the GitHub Actions run or the exact commit you are testing. Keep the
run link and commit SHA with your feedback, since development builds can share
the same version number.

### Desktop installer

1. Sign in to GitHub and open the requested successful run of
   [Validate Desktop installers](https://github.com/spectrochempy/spectrochempy_assistant/actions/workflows/desktop.yml).
   Under **Artifacts**, download the `desktop-preview-…` archive for your
   operating system and CPU architecture. An installer must be built for
   that target. Ask the maintainer for a build if the archive is missing or
   has expired. See [GitHub's artifact download guide](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts).
2. Extract the archive, check the installer's SHA-256 against its companion
   `.sha256` file, and install it. See the [Desktop installer guide](https://github.com/spectrochempy/spectrochempy_assistant/blob/main/docs/desktop-installers.md)
   for the package formats and first opening instructions.
3. Open a separate test workspace and use a copy of the study or an included
   example. For an external agent trial, start in read-only mode. Enable
   notebook edits and execution explicitly when the trial calls for them.

### Standalone JupyterLab extension

Use the `spectrochempy_assistant_lab-…-py3-none-any.whl` built for the commit
under test. If a standalone wheel is unavailable, check out that commit and
run `python scripts/build_extension.py` from the repository root to package
its bundled extension. Follow the [JupyterLab extension setup](https://github.com/spectrochempy/spectrochempy_assistant/blob/main/docs/extension.md)
in a separate JupyterLab server environment. Use the absolute path to the
built wheel in each install command in place of the release wheel filename.
The build prints a path relative to the checkout root by default. Keep the
`[mcp]` suffix inside the quotes when installing the MCP extra.

When reporting a problem, include the run link or commit, operating system,
architecture, testing steps and the result you observed.

## Try the included FTIR example

Once your workspace is installed, you can compare two PCA fits without
downloading a notebook, supplying measurements or connecting an AI account.

1. In Desktop Home choose **Preview demo** or **Help & resources → FTIR example ·
   Compare PCA fits**, then **Copy to my workspace**. In standalone JupyterLab choose
   **Create FTIR example…** in Assistant Home. Create the study.
2. In **Workflow**, expand **PCA analysis** to review the four linked steps.
   Review the code and select **Run notebook… → Archive and run** below
   the methods. If you dismissed the offer, **Clean run…** restarts the
   kernel and runs all cells after confirmation.
3. In the notebook change `n_components=2` to `n_components=3`.
   Choose **Run remaining cells…** and confirm the fit and two plots.
4. Open **Fit 1** in **Workflow** and choose **Compare PCA runs…**.
   The third component explains about 4.6% of the variance in these
   synthetic spectra. The PC1/PC2 scores can look very similar.
   Use **Study notes** to explain whether you would keep the third component.

## Try the 1D NMR example

1. In Desktop Home, choose **Help & resources → 1D NMR example · Adjust phase**.
   The study includes a synthetic proton signal with two peaks.
2. If you need the NMR plugin, choose **Manage software…**. In an alpha
   workspace we recommend **RC** for SpectroChemPy and NMR. For alpha 5,
   the recommended versions are `1.5.0rc3` and `0.8.0rc4` respectively. Select the
   components to install and apply the changes. Existing channels are preserved
   unless you change them.
3. Choose **Copy to my workspace**, create the study, review the notebook and
   select **Run notebook…**. Inspect the two peaks after the Fourier transform.
4. Select the cell containing `trial`. In **Help & results → Help**, open the
   phase tool for that call. Keep PHC1 at zero and adjust PHC0 until both
   peaks are positive and symmetric. Update the call and rerun the remaining cells.
5. The final plot deliberately starts with an incorrect legend. Use **Check
   phase label** in Help to find the discrepancy. Make the label match your
   chosen PHC0, rerun the plot and record your observations in **Study notes**.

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

## Find a gallery notebook

With a ready workspace, choose **Start from a gallery example…** on Desktop
Home. In the Desktop or browser study panel, choose **+ New study…**
then **Start from → Gallery example**. Search by method,
plugin or dataset. Try **MCRALS** for mixtures, **PLS** for calibration or
**SIMPLISMA** for initial profiles. Desktop also offers **Open documentation**.
Search **NMR** or **RMN** for the plugin gallery. Try **RMN Bruker** and
select **Read a Bruker TopSpin 1D FID**. Install `spectrochempy-nmr` in the
workspace before running it. The gallery reads the core and NMR documentation
indexes independently. If one site is unavailable, the other can still appear.
Select an example, check the study title and create the study. The Assistant
downloads only the selected notebook, using its example page for NMR.
Review code before running. Some examples require additional data or plugins.

Automatic detection follows references between cells before execution.
It can link a Bruker read, apodization, processing and plotting without a
model fit. Several calls in one cell can share a step. For a fit, check the
inputs, explicit numeric settings and plots in the linked steps.
A pipeline can show the stages declared in its constructor.

**Visualization** alone means only plotting was recognized in that group.
Loops, dynamic code and variable reuse can leave missing or incorrect links.
Check the linked code before running it. These suggestions do not verify
what ran or establish scientific provenance.

For a comparison, use **Run from here…** or **Clean run…** twice, changing
a model setting between runs. Open **Compare notebook runs…**. Where available,
**Model at cell completion** shows selected public settings, result parameters,
diagnostics and output shapes. The model must still be named in the Python
kernel and the kernel needs the Assistant bridge. A later fit in the same cell
can replace it. A missing summary leaves the code and displays available.
Check inputs and units before interpreting differences. Only confirmed runs
collect these summaries.

## First comparison with the PCA gallery example

How much variance do you gain by keeping five components? Try two fits on
the same spectra. You can compare the plots without saving a project trial.

1. In Desktop Home, choose **Start from a gallery example…**, open
   **Explore an IR series with PCA** and select **Import notebook**.
   Create the study. Check **Current study** and open its notebook.
   The example needs the sample file `irdata/nh4y-activation.spg`.
2. In **Workflow**, check the cells linked to
   the read, mask, fit and plots.
3. Above **Workflow** and **Project**, choose **Run notebook…** under
   **Restore notebook session**. Review the code and select **Archive and run**.
   If you dismissed the offer, **Clean run…** restarts the kernel, clearing
   its variables, and runs the notebook from the beginning after confirmation.
4. In `scp.PCA(n_components=0.999)`, the threshold requests 99.9% of the
   variance. Count the components in the scree plot. Now replace `0.999`
   with `5` to request exactly five components.
5. Before pressing Shift+Enter, choose **Run remaining cells…** below the
   methods. Check that the preview includes the fit and both plots, then
   confirm. This keeps the changed code and its plots together in one run.
6. Expand **Fit 1** in **Workflow** and choose **Compare PCA runs…**.
   Select the two settings. Compare the variance explained by the extra
   components. The score plots may look similar because they show only
   the first two axes.

### Which history do I need?

- **I ran the notebook before adding the workflow.** **Executed** means the
  notebook shows an execution count. PCA history starts with a complete
  linked run. Save any kernel variables you need, then choose **Clean run…**
  to restart and run all cells before changing the component count.
- **I forgot to record a trial.** Check **Compare notebook runs…** below
  the methods for the cells you ran, even without a workflow.
  For linked PCA plots, also look under the fit for **PCA history**.
  It becomes **Compare PCA runs…** after two complete displays.
- **I used Shift+Enter.** Run each linked PCA plot through the last one
  to complete the display. Each successful cell also gets its own
  notebook history entry by default.
- **I want to reuse the scores or explain my choice.** After the plots,
  run `scores = pca.scores`. On the fit step, choose **Save to Project…**,
  select `scores`, add your observation and choose **Save copies**.
  Repeat for each fit before replacing the model. Recalculate any scores
  you only kept as images. In **Project → Trial history…**, select a trial
  and choose **Compare with…**, then **Record decision…**.

## Select data

Choose **Browse data…** next to **Study notes** for **Study data** or
**Default folder** (the SpectroChemPy data directory, often `testdata`).
Double-click a folder to open it. Select a file or acquisition folder to make
it available in **Active context** and **Read data**. Browsing the default
folder leaves the study’s data link unchanged.
Selecting data does not load it, append notebook cells, or run a computation.

Original measurements can remain outside the workspace. A data link is access
to the originals, not a copy or read-only protection. Keep original measurements
and work on processing copies. If a folder is unavailable, check its disk,
network location or link before asking for analysis.

**Settings → Preferences** changes the default data folder and CSV separator for
new kernels. Existing studies retain their paths and running kernels retain
their current preferences.

## Use guides

Under **Workflow**, choose **+ Add method…**.

- **From notebook** runs **Analyze notebook** to review remaining suggestions. No cells run during analysis.
- **Import, inspect, and visualize** provides cell previews for reading,
  inspecting, plotting and saving data.
- **NMR · Create experiment** wraps a dataset with `scp.nmr.Experiment(fid)` and displays the experiment directly. The NMR plugin supplies the rich notebook display.
- **1D NMR · Fourier transform** uses `fid.fft()` or, for an Experiment, `experiment.process(apodization=None, phase=None)`. Check the input type and optional size. Enter a point count, `64K` (1K = 1024 points) or a product such as `64 * 1024`. The preview shows `size=65536`. Use at least the acquired length.
- **1D NMR · Phase correction** uses `spectrum.pk()` with editable angles in degrees. For these three actions, check the suggested names and code, then insert a linked cell below the selection. Run it yourself. **Help & results** can flag a literal degree label in `scp.plot_multiple` that disagrees with a directly assigned zero-order phase.
- **Custom step… (manual)** adds a reminder you can link to a cell yourself.

Existing methods remain editable. A study can contain up to eight methods.

In the open study notebook, select a step to jump to its first linked code
cell. **Cell links and calls** lists the other links and individual calls.
Letters identify workflow steps across methods. Code cell numbers follow notebook order.
Markdown headings group related steps in the panel without changing the notebook.
The expanded step shows settings recognized in code when available. **Notebook output**
summarizes saved notebook output and can outlive the kernel session. For kinetic
models, compare the starting rates with the optimizer output before interpreting them.

New trials saved while
the step is current refer to it. Selecting a step runs no cells. Custom steps linked
to code show the notebook's execution record. **Edited** means the source
changed. **To rerun** flags code after a change, missing run or break in execution order.
An execution count can survive a kernel restart. Other steps support manual
marks such as **Done** and **Skipped**. Choose **To do** to clear a mark.
**Next step** moves within the method. **Deselect step** clears the current
selection. Both keep your marks. Editing a step’s text resets its mark.
These marks are reminders for the researcher, independent of scientific validation.

The right sidebar opens with your first study. Use its SpectroChemPy icon to hide or
reopen it. You can also choose **Help & results** under **Study** on the left.
The browser remembers your choice.

- **Help** follows the selected cell. It shows an excerpt from the notebook, recognized
  calls and short introductions to supported methods with links to tutorials.
  For simple coordinates built with NumPy inside a Coord constructor it can
  suggest using scp.Coord.linspace directly. Suggestions never change code.
  Help summarizes the recorded exception and up to three distinct Python warnings
  recognized in the selected cell’s standard error stream. Full outputs remain in the notebook.
  After a failed assignment, the kernel may still hold an older value. Help names
  the target when the traceback identifies a single supported assignment.
  When SpectroChemPy reports a short FFT or zero-fill target, Help shows the
  requested and available lengths and the minimum size that keeps all points.
  This also works when the requested size comes from a variable.
  For a simple 1D NMR read and FFT, Help can compare the displayed FID length,
  the requested size and a grid mentioned explicitly in the preceding Markdown.
  Help can also look up a SpectroChemPy name, such as scp.fft or
  scp.nmr.Experiment.process, in the study kernel. It reports the installed
  versions and kernel Python path, candidate signatures and short docstrings,
  and an optional documented parameter. These are static suggestions: internal
  members may appear, signatures can be partial, and dynamic methods may be
  missing. The lookup runs no cell and changes no notebook content.
- **Results** summarizes recognized notebook displays. Run the notebook to fill
  in missing results. Review the proposed cells before confirming. For MCR-ALS,
  display the fitted model's result at the end of the fitting cell to compare
  relative reconstruction errors, iteration counts and ALS convergence. A successful
  kinetic optimizer can coexist with an ALS loop that did not converge.
  Check the inputs and preprocessing before comparing fits. Changed or out-of-order
  cells can hide earlier values until rerun.
- **Journal** previews your existing study notes and opens them for editing.
- **History** gives access to recent runs, comparison and the study project.
  Save reusable datasets explicitly with **Save to Project**.

Connected agents receive guidance to prefer equivalent public SpectroChemPy calls
and preserve coordinates, masks and units when writing notebooks. Check the code
and the installed API before accepting a proposed substitution.

Under **Workflow tools**, **Preview notebook** shows the current cells and the proposed additions
in notebook order. **Generate missing steps** focuses on gaps. Both let you
edit and select proposals before **Insert selected cells**. Use the arrows
to reorder proposals in the same gap. Add Markdown explanations if useful.
The original import method provides code. Other methods offer editable
Markdown instructions. Choose a file in **Read data** or link the relevant
read cell when several datasets are present. Detection uses simple code patterns.
Check the order and variable names before insertion. No cells run automatically.

When a gallery example opens in a running session, the panel follows its new
study. For an existing read call, choose **Add & link** in **Suggested steps**.
**Read data** shows the output variable and a path when it can identify a
literal in the call or an earlier assignment. This uses notebook order and
does not verify execution. Linking keeps the original reader options intact.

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
including a note explaining your choice. **Go to Code cell** returns to the cell
even after you move it. Clicking a cell linked to one step selects that step for
new trials and keeps the cursor in the notebook. If several steps share
the cell, choose **Show step**. Running a cell and advancing automatically
leaves the selected step unchanged. Clicking a cell without a link closes
the step details and clears the current step for future trials.

For a longer study, choose **Workflow → Organize notebook…**. The preview
preselects eligible Python cells with at least eight lines. Check or uncheck
cells individually. Expand any row to adjust splits and Markdown paragraphs.
The count covers selected cells only. Existing Markdown, unselected cells
and protected cells stay intact. If a cell has a syntax error, use
**Organize cell…** to locate the line. Review the preview again if the
notebook changes while the dialog is open.

For multiline Python, select the cell and choose **Organize cell…** below
the run controls. Check a statement to start a new cell or uncheck it
to merge it with the preceding code. The suggested text appears as ordinary
Markdown paragraphs. Edit it, leave individual fields blank or uncheck
**Add Markdown text**. **Cancel** discards
the preview. **Export notebook…** saves the organized notebook in a folder
you choose in JupyterLab. Data files stay in place. Check relative paths
when exporting elsewhere. If any cell is protected, only export is available
because restoration replaces all cells. **Apply to notebook** first saves all cells,
including unsaved edits and outputs, and step links in the study's
`history/` folder. Each linked step then points to all the resulting code
cells. Applying or restoring a layout pauses automatic linking across
the study so that newly detected methods cannot block restoration.
Resume it under **Workflow tools** when ready. Use **Analyze notebook** to review new methods explicitly. Review
those links after undoing in JupyterLab.

In **Workflow → Workflow tools → Notebook history…**, choose a version and select
**Restore previous version**. This saves the current cells and links first,
then replaces them. The workflow methods and steps must still match.
Notebook settings and kernel state stay unchanged. Use **Clean run** to
recreate the restored session.

The preview uses Python syntax and does not run code. It keeps compound
statements together. A split can change visible outputs and cell metadata
such as tags stays on the first part. Splitting clears that cell's saved
outputs and execution count in the resulting notebook. Check later outputs
with a fresh run before relying on them.
**Unlink** removes the bookmark and keeps the cell.

Expand a linked step and choose **Calls in this cell** to inspect detected
calls, selected arguments and output names. Select a call to highlight its
lines. **Definition** takes you to a local function when its definition
can be identified. No code runs. The list shows call sites, even for
repeated calls in a comprehension. Loops, dynamic code and reassignments
can leave gaps. A plus sign after the count indicates a partial list.

Automatic detection can recognize a fit on a variable assigned in the
notebook, including a model from a plugin such as `scp.iris.IRIS(...)`.
For example, after `b.fit(X)` and `clean = b.transform()`, a subsequent
`model.fit(clean)` can appear in the same workflow. **Input X · last assignment**
identifies where the input variable was last assigned when the panel could
not trace it to a reader. Check that cell and any earlier preparation.
The labels show selected literal settings from the constructor. Expressions,
later changes and defaults may affect the actual parameters.

Expand a step to
inspect its source cells, including masks and plot calls. No project trials
are created. The proposal follows notebook order and can miss indirect calls,
branches and changes made in the kernel. Review the links after editing code.

A **Workflow** combines one or more methods. Methods start collapsed.
Expand a method to see its steps or click a cell linked to a single step
to open it. Run controls follow the methods. On a long workflow they stay
at the bottom of the panel when there is enough room. Cell and notebook
editing tools follow the run controls. **Edit method…** changes that method alone.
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
Enter a **Method name** to rename a custom method. Workflow
numbers count code cells in notebook order, skipping Markdown and raw cells.
Rerunning a cell changes its execution count independently.

If the order of linked code cells
differs, **Order differs** appears above the run buttons in **Workflow**. Choose **Apply workflow order…** and review the changes before
**Move cells**. For a simple read and mask in the same cell, placing a
plot between them offers **Split cell and reorder…**. Confirm with **Split and reorder**. Review the three parts
and rerun from the read cell to see the unmasked spectra. Other shared
cells move once, at their first step. Markdown and
unlinked cells keep their positions. Check headings, inputs and outputs
before rerunning any code.

**Open guide** displays the reference. **Adapt in study** opens
a study copy shared by occurrences of that method. **Change…** under **Active context** selects a dataset already loaded in the kernel.

Guide choices, edited steps and the selected source are saved with the study.
A guide being available, or its sources having been checked, is not scientific
validation. Review the method and results for your experiment.

## Try a code variant

In a study notebook, select a nonempty Python code cell. The branch icon
**Code variants** comes first in the cell toolbar. The adjacent split icon
**Organize cell…** opens the same preview as the panel. JupyterLab
can hide the toolbar if the line is too wide. For a linked cell you can also
open the corresponding step in **Workflow**.

- **Try a variant…** starts with a copy of the current code.
- After an edit, the icon turns orange. **Run as new variant…** previews
  the edited cell and the rest of the notebook. If the kernel needs the
  initial import, review the proposed run from the beginning. Confirm to
  archive the code pair when available and run the previewed cells.
- **Compare changes…** highlights the changed span. **Restore previous code…**
  lets you review an earlier version before replacing the current source.
  **Variant history…** lists different archived code versions for this cell.

The earlier code observed in this session may be the code at opening.
It is not proof of what produced a saved output. Editing alone creates no
archive. Restoring code leaves the outputs and kernel state unchanged.

Choose a linked step and, if necessary, the code cell. **Try a variant…**
shows its current source. Edit the proposal or choose a saved version.
**Archive & apply** stores both texts in `variants-<cell-id>.local.json`
in the study folder and replaces the source in the open editor. Review
both versions for secrets before applying or sharing the folder.
The editor keeps existing outputs from the previous run. Save important
datasets before running the new code. Restoring code does not restore the kernel.

Use **Save to Project…** to select live datasets and enter the actual parameters
and observations. The step label describes your plan. Recording a trial does
not prove a particular proposal was run. Open **Compare trials…** from a step
with a saved trial and choose another trial to compare. Scientific decisions
remain in Project.

## Run through the end of the notebook

In Desktop, **Settings → Preferences → When opening a study from Home** defaults to offering a run. You can hide the reminder or choose automatic execution for fresh Python sessions. In automatic mode review the cells, tick the approval checkbox and run once. After a successful run the same code can run again without a prompt when the Python session is fresh (no recorded inputs), even if **Later** hid the reminder. If the session already has inputs or could not be verified, automatic mode does not run it and reports why in the panel; use **Clean run…** to refresh the session. Changes to code or its order require review. Switching away from automatic mode clears approvals for this workspace. Switching tabs or opening through MCP does not trigger a run.

Only approve notebooks you trust. Python can access files outside the workspace and the network. Every run can repeat exports or other side effects. Approval checks notebook code only. Imported modules and data can change independently.

When the current Python session has no recorded inputs, **Start here** or **Restore notebook session** appears below the methods in **Workflow**. **Run notebook…** previews
all code before you confirm. **Later** hides the offer for this kernel
session. Saved plots can still be visible even when the kernel is new.
Opening a study does not execute notebook code unless Desktop's automatic opening option has a saved approval for a fresh Python session.

Workflow uses notebook order, including code outside the method. Empty cells,
Markdown and raw text are skipped. Editing or pressing Shift+Enter alone
never launches the rest of the notebook.

- **Run remaining cells…** starts at the first edited, missing, failed or
  out-of-order run. In **Explore an IR series with PCA**, edit `n_components`
  to include the fit, or press Shift+Enter first to start at the plots.
- **Run from here…** starts at the selected notebook cell.
  **Try a variant… → Run variant…** starts at the proposed edit.
- **Clean run…** restarts the kernel, discards variables and runs from the
  beginning. Use this when execution counts could belong to another session.

In the selected study, Shift+Enter on a single code cell and partial Workflow
runs in Python check whether the current kernel
has `scp` if the run would skip `import spectrochempy as scp`. If it is
missing, the preview starts at the beginning, without restarting the kernel.
Cancel to leave the cells untouched. If `scp` is present, Shift+Enter runs
only that cell and advances as usual. Opening a study never runs the import.
A live `scp` alone cannot guarantee that earlier datasets still exist.

Check all code in the preview for file writes and other side effects. After
confirmation the Assistant saves a new notebook copy in the study’s
`history/` folder before applying a variant or running code. It includes
unsaved edits and outputs, which may contain sensitive data. It cannot
restore kernel memory or undo file writes. An error stops the run.

## Compare notebook runs

Choose **Compare notebook runs…** below the methods in **Workflow**.
Each new general run includes the order, type and source of every cell,
including unexecuted code, Markdown and raw text. Only executed cells carry
counts, plain text, PNGs and available model summaries. **Not run here**
means the code was present but its outputs were not recorded in this run.

Read changes from left to right. **Changes only** filters to added, removed,
edited or reordered cells. Highlighting spans the first to last difference.
Matching uses cell IDs. Recreating cells with new IDs can appear as removal
and addition. Older runs without a layout cannot establish deletions.

Use **Copy source** to reuse a cell or **Restore as new notebook…** then
**Create copy** to write a separate notebook in the study folder. Open it
from the file browser. The copy keeps the ordered cell sources and starts
without outputs, cell metadata, attachments, or kernel state. Review the
code and inputs before executing it. The original notebook stays unchanged.

With the study notebook active, **Include JupyterLab and MCP runs** also
records successful executions from shortcuts, menus, toolbars and live
MCP cell requests by default. Shift+Enter records one cell. Run All groups
the cells in one entry. Opening or editing a cell alone saves no run.
Clear this checkbox before running sensitive code. The preference applies
to all studies in this browser. Confirmed Workflow runs and the separate
linked PCA history still work.

The general history and each linked PCA history keep up to 30 runs or
16 MB per file, whichever comes first. New successful saves remove the
oldest entries first. A single run above 16 MB leaves earlier entries
intact. Notebook backups in `history/` are separate.

To keep a run, choose **Save to Project…** on the step. Select live datasets
and keep **Include trial details** checked. Review **Keep a notebook run
with this trial**. A suggestion matches linked code and execution counts.
It cannot verify that the selected datasets came from that execution.
Preview the code and displays, choose a different run or **No run attached**,
then choose **Save copies**. In **Project → View trial…**, expand **Saved
notebook run**. This copy stays in `results/` alongside the native project
after the temporary entry expires. Keep the study folder together.

The archive can be read by connected agents with study access. Check for
sensitive content before execution. It does not include live Python objects.
Use **Save to Project…** to keep selected datasets and scientific observations.

## Compare PCA runs without recording trials

Under the linked fit, **PCA history** becomes **Compare PCA runs…** once
two displays are saved. The two selectors initially show the last two runs.
Check the recorded code, text outputs and matching PNG plots side by side.
The parameter in each label is the requested value, which can be a variance
threshold. Times refer to the local archive. Input equivalence is unverified.

Workflow runs and Shift+Enter on the final linked plot save complete displays
in the study folder. Review for sensitive content before sharing. Opening
the notebook alone does not save a run. To reuse an earlier fit, choose
**Try a variant…** on the fit cell and review the saved code in the selector.
This does not restore the kernel or the original data. Use **Save to Project…**
for datasets, observations and decisions in Project.

PCA display history recognizes a single-cell PCA with a numeric
`n_components`, a fit and optional result display. It follows consecutive
linked plot calls on the same variable. Other code still runs through the end.

## Reset a workflow or delete a study

**Workflow → Workflow tools → Reset workflow…** removes methods, progress, links and
ignored suggestions. The notebook, code history, notes, selected data,
Project and trials remain. You can review suggestions again.

**Delete study…** below the study selector moves the entire study folder to the
Jupyter server's Trash. Save or close modified files first. Check the
folder and type the study name to confirm. Local measurements in the folder
move with it. An external folder linked from the study stays in place.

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

Select **Include trial details** to keep a record of this save. You can identify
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

The panel works with or without an external agent. Use **Active context → Copy context for an agent**
to share the selected source, guide steps and notebook location explicitly.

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

When closing Desktop, **Quit without saving** discards current unsaved edits
in all open Desktop notebooks and files. Earlier saves and autosaves remain on disk.
Other browsers must save their work first. **Cancel** keeps Desktop open.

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
