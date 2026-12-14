# SpectroChemPy Assistant

SpectroChemPy Assistant helps you keep a spectroscopy study together in
JupyterLab. Run your analysis in a notebook, save selected datasets and record
why you chose one result over another. Reopen the study after a kernel restart
to pick up where you left off.

[Download Desktop](#download-the-desktop-preview) to set up a scientific workspace or install the
[independent extension](docs/extension.md) in a JupyterLab environment you
manage yourself. You can work without AI or connect an external agent through
the Model Context Protocol (MCP). Your notebook, saved results and study notes
stay in the study folder and remain accessible without an AI account.

> **Experimental preview.** Expect bugs, incomplete features, breaking changes
> and changing file/configuration formats. Keep independent backups and inspect
> scientific results. Check each guide against your data and experimental
> conditions before using it.

## Try the beta 3 candidate

Start with the [included FTIR example](docs/usage.md#try-the-included-ftir-example).
Choose **Start from a gallery example…** in a ready Desktop workspace
or **Gallery examples…** above **Current study** in browser JupyterLab.
In Desktop's study panel, expand **Study tools** to find the same button. Search for PLS,
MCRALS or SIMPLISMA. Review the imported notebook and its data requirements.
Use **Compare notebook runs…** to see available model parameters and diagnostics
after two confirmed runs. See the [walkthrough](docs/usage.md).

Compare two PCA fits using the synthetic data that come with the application.
You can try the complete exercise without connecting an external agent.

## Compare two MCR-ALS trials

These steps describe the **development version**. The downloadable beta below
has an earlier study panel.

Start with a study notebook and a set of IR spectra. You can link an existing
data folder without copying your measurements. The optional workflow starts
empty, so you can combine methods such as PCA followed by PLS, repeat a method
or add a custom step. To start from a file, add **Import, inspect, and visualize**
and choose **Read data → Browse… → Preview code…**. **Insert cell** links a new
cell to the step. Run it yourself, then follow the steps to inspect, plot and
save the dataset.

1. **Plan the analysis.** Open a study and choose **Workflow → + Add method…**.
   Add MCR-ALS and select a step to focus on. Run the analysis in your notebook
   with three components. Choose **Link current cell** to bookmark the code
   or a Markdown note. **Go to Code cell** and **Show step** take you between them
   without executing code or using AI. Code cells are numbered in notebook order,
   skipping Markdown and raw cells. Rerunning a cell changes its Jupyter execution
   count but leaves its workflow number unchanged. **Analyze notebook** finds suggested
   steps in existing code. You can review each suggestion after Shift+Enter.
   For a recognized analysis such as the IR PCA gallery example, choose
   **Review workflow** to link the steps. If you then add `dataset.plot()`
   before the fit, choose **Review new plot → Update workflow** to insert a
   separate step when the existing method matches unambiguously.
   Custom steps linked to code show execution records from the notebook.
   **Partial** means only some linked code cells have execution counts.
   **To rerun** flags later code after edits, missing or out-of-order runs.
   Counts can survive restarts, so verify your
   kernel state before relying on a result. Scientific decisions remain
   separate in the trial history.
   Use **Edit method…** to name a custom method and reorder steps.
   Under **Order differs**, review the proposed move or split before changing notebook cells.
   **Try a variant…** archives the original and proposed code in the
   study folder. Review both for sensitive content before applying.
   In the gallery PCA, edit `n_components` and press Shift+Enter.
   **Run remaining cells…** previews all remaining code, including unlinked cells.
   **Run from here…** starts at the selected cell. **Clean run…** restarts
   the kernel and runs all code. Each confirmed action first saves the
   current notebook and outputs in the study’s `history/` folder.
   **Compare notebook runs…** compares confirmed runs for any method by cell ID.
   **Compare PCA runs…** appears under the fit after two complete displays.
   Compare saved code and plots without recording a Project trial.
   **Study tools** offers separate actions to reset the workflow or move
   the entire study to the server’s Trash.
2. **Keep related results together.** Choose **Project → + Save datasets…**
   in the study panel. Select the concentration
   profiles and spectra together and name the group “MCR-ALS · 3 components”.
3. **Record each trial.** Select **Record a trial** before saving. Choose
   any previously saved inputs, enter the parameters and note what you observed.
   If the fit is still in the kernel, review any matching diagnostics and
   check the ones to include. Repeat with four components. Use **View trial… → Add to study notes** to
   append a reviewed entry describing the fit.
4. **Explore the branches.** Open **Project → Trial history…** and select a
   trial to inspect its parameters, observations and results. Choose **Load**
   to restore a dataset into a fresh kernel variable and try a different analysis.
5. **Explain your choice.** Use **Compare with…** to review two trials side by
   side. Record a provisional or confirmed decision, its scope and remaining
   checks. You can revise it later and add individual revisions to the notes.

Each dataset save writes a complete native SpectroChemPy Project (`scp.Project`) archive
under `results/`. Earlier `.pscp` files remain on disk. Keep them together with
`study.json` when backing up the study. Inputs and parameters are your own
declarations. Review the suggested sequence of notebook cells for each output
and choose whether to link their revisions to the trial. The sequence follows
recent Python assignments and can miss steps such as in-place changes.
When you use a dataset restored with **Load**, you can link the new result to
its saved input and the earlier trial, even across notebook sessions.

See [working with studies](docs/studies.md) for storage details and the
[panel guide](docs/usage.md) for kernel requirements and step-by-step instructions.

## Download the Desktop preview

**0.1.0-beta.2** includes four installers. Choose the one for your operating
system and processor. You can open Desktop without installing Python or Node.
Creating a scientific workspace requires an internet connection.

| Platform | Direct installer download |
| --- | --- |
| Linux x64 — Ubuntu 24.04 | [Download .deb](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.1.0-beta.2/spectrochempy_assistant_0.1.0-beta.2_linux_amd64.deb) |
| Windows x64 | [Download .exe](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.1.0-beta.2/spectrochempy_assistant_0.1.0-beta.2_win_x64.exe) |
| macOS — Apple Silicon | [Download .dmg (Apple Silicon)](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.1.0-beta.2/spectrochempy_assistant_0.1.0-beta.2_mac_arm64.dmg) |
| macOS — Intel | [Download .dmg (Intel)](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.1.0-beta.2/spectrochempy_assistant_0.1.0-beta.2_mac_x64.dmg) |

The Windows installer is unsigned. The macOS apps have an ad hoc signature and
are not notarized. See the [first-launch instructions](docs/desktop-installers.md#first-opening-macos-and-windows-security-alerts)
and the [beta 2 release notes and checksums](https://github.com/spectrochempy/spectrochempy_assistant/releases/tag/spectrochempy_assistant-v0.1.0-beta.2).

### Linux and Windows installer testing

- **Linux x64.** The beta 2 `.deb` was tested on Ubuntu 24.04. Its bundled
  Python requires glibc 2.38 or newer and will not start on stock Debian 12
  or Ubuntu 22.04. The development build targets both systems and adds a [portable AppImage](docs/desktop-installers.md#portable-linux-preview)
  for testing on systems with FUSE 2 and a working Chromium sandbox. Beta 2
  does not include an AppImage. Use the native package for Desktop MCP setup.
- **Windows x64.** Use the `.exe` above. To try it without installing on your
  main system, follow the [Windows 11 Sandbox instructions](docs/desktop-installers.md#optional-windows-11-desktop-check).
  The offline trial checks setup, the bundled controller and window startup.
- **New package targets in development.** The [installer guide](docs/desktop-installers.md)
  covers the Fedora x64 RPM, Ubuntu ARM64 `.deb` and Windows 11 ARM64 `.exe`.
  These packages are absent from beta 2. Choose a file matching your processor
  and package manager when it appears in a release.

See [platform checks and limits](docs/desktop-installers.md#qualification) for
the difference between desktop launch tests and scientific workflow validation.

## Optional external agents in the development version

Connect a client such as Codex or Claude Code using the
[Desktop settings](docs/usage.md#use-an-external-agent) or the
[local JupyterLab setup](docs/extension.md#study-context-and-local-mcp).
In the independent extension, explicitly share the study notebook before
asking an agent to work on its live contents. Review the data you share and
your provider's usage conditions.

## Development status

The current preview is **spectrochempy_assistant 0.1.0-beta.2**, intended for
broader interface trials. It includes the simplified study panel, direct return
to Desktop Home, offline application help and What's new, an Updates page, and
creation of a separate workspace from supported settings of an existing one.
Guides and agent supervision remain experimental and require scientific review.
See [What's new](docs/whatsnew.md) for a concise feature summary.

The `main` branch can evolve beyond the downloadable preview. Published assets
are tied to their release tag; repository documentation follows `main`. Pulling
the source does not update an installed application or its scientific workspace.

## Provisional roadmap

Our immediate priority is a simple, reliable path from data to an understandable
notebook.

- **Make everyday work reliable:** installation, AI connection, study switching,
  saving, restarting and software recovery across supported platforms.
- **Simplify guided analysis:** expose a small set of tested workflows, with
  reproducible examples and clear experimental status for other guides.
- **Improve from real use:** collect optional local feedback, record corrections
  and use reproducible trials to improve guides progressively.
- **Expand scientific coverage:** add workflows supported by executed examples
  and documented limitations, starting with common spectroscopy and 1D NMR tasks.
- **Improve distribution and documentation:** prepare subsequent Desktop previews,
  investigate signing/notarization and connect user documentation with the main
  SpectroChemPy documentation.

Priorities may change with user feedback. This roadmap is not a release schedule.
See the [detailed roadmap and acceptance checks](docs/roadmap.md) for what exists
and what remains planned.

## Source development and command-line tools

For the Electron Desktop source launcher, see [Desktop development](docs/desktop.md).
The Python wheel retains the
workspace command-line tools, JupyterLab extension and workflow guides:

```sh
python -m pip install .
spectrochempy-assistant --help
```

`spectrochempy-assistant` and `spectrochempy-setup`, without arguments, open the
installed Electron Desktop. They do not download or bundle Electron in the
Python wheel. For a custom application location, set `SCPY_ASSISTANT_DESKTOP`
to the Desktop executable (or the macOS `.app` bundle). Headless operations such
as `--install`, `--launch` and `--restore-software` remain available. No Tcl/Tk
installation is required. See [release preparation](docs/releasing.md).

The default scientific profile currently pins SpectroChemPy 1.4.0, JupyterLab
4.6.7 and Python 3.13. An exact release, official GitHub revision or local source
checkout can be selected for a new workspace. A 1.5 development installation
must report the actual installed revision; this prototype does not relabel 1.4.
The Assistant application version is independent of the scientific package versions.

## Documentation

Repository documentation follows `main`; use the downloadable preview's release
notes for its exact feature set and qualification.

- [Start here](docs/quickstart.md)
- [Application and JupyterLab user guide](docs/usage.md)
- [What's new](docs/whatsnew.md)
- [Studies and external data](docs/studies.md)
- [Guides and AI](docs/guides-ai.md)
- [Updates, restart and recovery](docs/management.md)
- [Read the Docs integration](docs/rtd.md)
- [Development and CI](docs/development.md)
- [Guide en français et première comparaison de deux PCA](USER_GUIDE.fr.md)

Build the English Sphinx documentation locally:

```sh
python -m pip install ".[docs]"
python -m sphinx -W --keep-going -b html docs docs/_build/html
```

Linux has been exercised locally. Native build and launch checks cover Linux,
Windows and macOS; consult the release notes and CI for the exact revision,
architecture and limits. Catalogue checks and UI tests do not establish
scientific validity or authenticated provider readiness.
See [validation limits](docs/validation.md).
