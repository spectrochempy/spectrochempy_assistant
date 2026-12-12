# SpectroChemPy Assistant

A desktop environment for spectroscopy with SpectroChemPy: organize studies,
work with Jupyter notebooks, and optionally use an AI assistant to help build
and explain your analysis.

Start with your own data or adapt an example from the SpectroChemPy gallery.
Keep scientific results in a notebook, with separate study notes for context
and decisions. Conversations and notebook explanations can follow your preferred
language; the interface is in English.

> **Experimental preview.** Expect bugs, incomplete features, breaking changes
> and changing file/configuration formats. Keep independent backups and inspect
> scientific results. Workflow guides provide context for an assistant; they are
> not universally validated scientific protocols.

SpectroChemPy remains an independent scientific library; using the Assistant
is optional.

An experimental [independent JupyterLab extension](docs/extension.md) can also
be built from this checkout for use in standard JupyterLab or JupyterLab Desktop.
It uses a separately managed Python environment and does not require the
Assistant application. This path is not yet a published or qualified release.

## Download the Desktop preview

| Platform | Direct installer download |
| --- | --- |
| Linux x64 — Ubuntu/Debian | [Download .deb](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.1.0-beta.1/spectrochempy_assistant_0.1.0-beta.1_linux_amd64.deb) |
| Windows x64 | [Download .exe](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.1.0-beta.1/spectrochempy_assistant_0.1.0-beta.1_win_x64.exe) |
| macOS — Apple Silicon | [Download .dmg (Apple Silicon)](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.1.0-beta.1/spectrochempy_assistant_0.1.0-beta.1_mac_arm64.dmg) |
| macOS — Intel | [Download .dmg (Intel)](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.1.0-beta.1/spectrochempy_assistant_0.1.0-beta.1_mac_x64.dmg) |

[Download spectrochempy_assistant 0.1.0-beta.1 and read the installation notes](https://github.com/spectrochempy/spectrochempy_assistant/releases/tag/spectrochempy_assistant-v0.1.0-beta.1).
Choose the asset matching your system and architecture. No existing Python or
Node installation is needed to open the application. Creating a scientific
workspace requires an Internet connection to download Python and scientific
packages.

Preview builds are **unsigned; macOS builds are not notarized**. Installation
and launch checks do not qualify every scientific workflow or AI provider.
See the release notes for platform checks and known limitations, and
[Desktop usage](docs/desktop.md) for the current source version.

## What you can do

- Create and reopen studies containing notebooks, notes and results.
- Access existing data folders without copying the measurements.
- Configure SpectroChemPy, optional scientific plugins and AI connectors.
- Work in embedded JupyterLab with a conversation associated with each study.
- Read and adapt workflow guides as context for your AI assistant.
- Manage software updates and restore a previous software configuration.

AI assistance is optional. Available connectors include Codex, Claude Code,
Mistral Vibe and OpenCode; provider authentication and usage conditions apply.
Scientific results require inspection and reproducibility checks. Software
restore points do not replace backups of research data or notebooks.

## Development status

The current preview is **spectrochempy_assistant 0.1.0-beta.1**, intended for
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
  selectable steps and clear experimental status for other guides.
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

Electron Desktop is the only graphical application. For its source launcher,
see [Desktop development](docs/desktop.md). The Python wheel retains the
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
