# SpectroChemPy Assistant

A local starting point for spectroscopy: configure an isolated scientific
workspace, open JupyterLab, create studies and adapt scientific workflow guides.
Optional AI connectors let you work in your preferred language.

> **Highly experimental software — use at your own risk.** Expect bugs,
> incomplete features, breaking changes and changing file/configuration formats.
> This preview is intended for evaluation, not dependable production work.
> Keep independent backups of studies and notebooks. Inspect scientific results;
> an available guide or a passing interface test does not validate an analysis.

This public project replaces the former standalone Assistant, preserved separately
as `spectrochempy_assistant_archive`. The SpectroChemPy library remains independent.

## Desktop preview downloads

Download the [Desktop prerelease and installation notes](https://github.com/spectrochempy/spectrochempy_assistant/releases/tag/desktop-v0.1.0-alpha.1):
Linux x64 (`.deb`), Windows x64 (`.exe`) or Apple Silicon macOS (`.dmg`).
These builds are **unsigned and not notarized**. Native CI checks installation,
Home and study creation; it does not qualify every scientific workflow, software
update, chat provider or platform security prompt. Intel macOS is not supplied.
See [Desktop usage](docs/desktop.md) and [validation limits](docs/validation.md).

## Current scope

The Desktop application embeds JupyterLab and provides a home screen for studies
and workspace/software management. It reuses the workspace configurator and
JupyterLab Assistant panel for
studies with external data and editable workflow guides, optional AI connectors,
and local software restore points. Interfaces and configuration may change
during these trials. Scientific results require inspection and reproducibility
checks; guide availability does not establish scientific validity.

## Provisional roadmap

- **Continue:** qualify development-version installation and recovery for official
  plugins and SpectroChemPy across native platforms.
- **Continue:** qualify preferred-connector persistence with real agent sessions
  and improve connection readiness and failure guidance.
- **Continue:** qualify scientific guides with executed examples and real agent
  trials; validate native installers on Windows and macOS.
- **Next interface work:** improve the integrated JupyterLab panel and Desktop
  welcome page, including themes, Help and optional News links.
- **Later:** connect the user documentation to the main RTD site.

This roadmap is provisional, without release dates or promises. See the
[detailed roadmap and acceptance checks](docs/roadmap.md).

## Source development and standalone configurator

For the Desktop source launcher, see [Desktop development](docs/desktop.md).
The commands below launch the separate Tk configurator, not the Desktop app.
With Python 3.11+ and Tk available:

```sh
python -m pip install .
spectrochempy-assistant
```

`spectrochempy-setup` remains an equivalent compatibility command. Native builds
can also be launched without installing Python first. Create an empty workspace,
click **Install**, then **Open SpectroChemPy Assistant**. Add optional plugins or AI
connectors from the management screen. In JupyterLab, open the **SpectroChemPy
Assistant** sidebar to create a study or browse the guides.

The default scientific profile currently pins SpectroChemPy 1.4.0, JupyterLab
4.6.7 and Python 3.13. An exact release, official GitHub revision or local source
checkout can be selected for a new workspace. A 1.5 development installation
must report the actual installed revision; this prototype does not relabel 1.4.

## Development releases

Desktop preview assets are available from the prerelease linked above.
The separate Tk configurator draft workflow is described in
[release preparation](docs/releasing.md). No PyPI publication is configured.

## Documentation

- [Start here](docs/quickstart.md)
- [Studies and external data](docs/studies.md)
- [Guides and AI](docs/guides-ai.md)
- [Updates, restart and recovery](docs/management.md)
- [Read the Docs integration](docs/rtd.md)
- [Development and CI](docs/development.md)
- [Detailed French prototype instructions](USER_GUIDE.fr.md)

Build the English Sphinx documentation locally:

```sh
python -m pip install ".[docs]"
python -m sphinx -W --keep-going -b html docs docs/_build/html
```

Linux has been exercised locally. GitHub CI checks Linux, Windows and macOS;
consult the checks for the exact revision and their limits before relying on them. Guide catalogue checks and UI tests do not establish scientific
validity. No authenticated AI model trial has been performed by this delivery.
See [validation limits](docs/validation.md).
