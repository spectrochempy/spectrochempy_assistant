# SpectroChemPy Assistant

A local starting point for spectroscopy: configure an isolated scientific
workspace, open JupyterLab, create studies and adapt scientific workflow guides.
Optional AI connectors let you work in your preferred language.

**Experimental prototype — under active development, not a stable release.** This project replaces the former standalone
Assistant, preserved separately as `spectrochempy_assistant_archive`. It does not
use that application's runtime. The SpectroChemPy library remains independent.

## Current scope

The prototype provides a workspace configurator, a JupyterLab Assistant panel,
studies with external data and editable workflow guides, optional AI connectors,
and local software restore points. Interfaces and configuration may change
during these trials. Scientific results require inspection and reproducibility
checks; guide availability does not establish scientific validity.

## Provisional roadmap

- **Next:** install development versions of official plugins from a pinned GitHub
  revision or local sources, with dependency checks and rollback.
- **Next:** remember the preferred AI agent/model and select it when opening chat;
  make connection readiness and failures visible.
- **Explore:** an optional local LLM for guide navigation, explanations and simple
  requests, with opt-in startup and selected-guide context.
- **Continue:** qualify scientific guides with executed examples and real agent
  trials; validate native installers on Windows and macOS.
- **Later:** a VS Code study workflow, followed by a dedicated panel if useful;
  connect the user documentation to the main RTD site.

This roadmap is provisional, without release dates or promises. See the
[detailed roadmap and acceptance checks](docs/roadmap.md). Development plugin
installation, automatic chat selection and the local LLM are not implemented yet.

## Try it locally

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

## Experimental release drafts

Native Linux, Windows and macOS downloads can be prepared through the manual
[release-draft workflow](docs/releasing.md). Version `v0.1.0-alpha.1` corresponds
to Python package version `0.1.0a1`. Release drafts remain private and no PyPI
publication is configured.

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
