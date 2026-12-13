# SpectroChemPy Assistant

SpectroChemPy Assistant helps you keep a spectroscopy study together in
JupyterLab. Run your analysis in a notebook, save selected datasets and record
why you chose one result over another. Reopen the study after a kernel restart
to pick up where you left off.

Use **Desktop** to set up a scientific workspace or install the
[independent extension](docs/extension.md) in a JupyterLab environment you
manage yourself. You can work without AI or connect an external agent through
the Model Context Protocol (MCP). Your notebook, saved results and study notes
stay in the study folder and remain accessible without an AI account.

> **Experimental preview.** Expect bugs, incomplete features, breaking changes
> and changing file/configuration formats. Keep independent backups and inspect
> scientific results. Check each guide against your data and experimental
> conditions before using it.

## Compare two MCR-ALS trials

These steps describe the **development version**. The downloadable beta below
has an earlier study panel.

Start with a study notebook and a set of IR spectra. You can link an existing
data folder without copying your measurements. The optional workflow starts
empty, so you can combine methods such as PCA followed by PLS, repeat a method
or add a custom step.

1. **Plan the analysis.** Open a study and choose **Workflow → + Add method…**.
   Add MCR-ALS and select a step to focus on. Run the analysis in your notebook
   with three components. Selecting a step does not execute code.
2. **Keep related results together.** Choose **Project → + Save datasets…**
   in the study panel. Select the concentration
   profiles and spectra together and name the group “MCR-ALS · 3 components”.
3. **Record the decision.** Select **Record a trial** before saving. Choose
   any previously saved inputs, enter the parameters and note what you observed.
   Repeat with four components. Use **View trial… → Add to study notes** to
   append a reviewed entry explaining which fit you retained and why.
4. **Explore the branches.** Open **Project → Trial history…** and select a
   trial to inspect its parameters, observations and results. Choose **Load**
   to restore a dataset into a fresh kernel variable and try a different analysis.

Each save writes a complete native SpectroChemPy Project (`scp.Project`) archive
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

| Platform | Direct installer download |
| --- | --- |
| Linux x64 — Ubuntu/Debian | [Download .deb](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.1.0-beta.2/spectrochempy_assistant_0.1.0-beta.2_linux_amd64.deb) |
| Windows x64 | [Download .exe](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.1.0-beta.2/spectrochempy_assistant_0.1.0-beta.2_win_x64.exe) |
| macOS — Apple Silicon | [Download .dmg (Apple Silicon)](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.1.0-beta.2/spectrochempy_assistant_0.1.0-beta.2_mac_arm64.dmg) |
| macOS — Intel | [Download .dmg (Intel)](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.1.0-beta.2/spectrochempy_assistant_0.1.0-beta.2_mac_x64.dmg) |

[Download spectrochempy_assistant 0.1.0-beta.2 and read the installation notes](https://github.com/spectrochempy/spectrochempy_assistant/releases/tag/spectrochempy_assistant-v0.1.0-beta.2).
Choose the asset matching your system and architecture. No existing Python or
Node installation is needed to open the application. Creating a scientific
workspace requires an Internet connection to download Python and scientific
packages.

macOS builds use an ad-hoc signature and lack notarization. Windows builds
are unsigned. Installation
and launch checks do not qualify every scientific workflow or AI provider.
See the release notes for platform checks and known limitations, and
[Desktop usage](docs/desktop.md) for the current source version.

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
- [French overview](USER_GUIDE.fr.md)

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
