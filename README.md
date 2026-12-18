# SpectroChemPy Assistant

**0.2.0-alpha.5 · Experimental preview**

SpectroChemPy Assistant brings your spectroscopy notebook, datasets and study
notes together in JupyterLab. Compare two runs, keep selected results and
record why you chose one analysis over another. You can work without AI or
connect an external agent through the Model Context Protocol (MCP).

> [!WARNING]
> **Do not use this alpha for production work.** The **Workflow** panel is an
> early prototype for demonstration and feedback. We expect substantial changes
> to how it identifies steps, links them to notebook cells and compares runs.
> Suggestions can be incomplete or incorrect. Try the examples or work on
> copies of your data, keep independent backups and verify scientific results.

[Download alpha 5](#download-alpha-5) · [User guide](docs/usage.md) · [What's new](docs/whatsnew.md) · [Give feedback](#help-us-improve-the-alpha)

## Try the workflow

**Start with the included FTIR example.** Use the synthetic spectra to
[compare two PCA fits](docs/usage.md#try-the-included-ftir-example).
You can complete the exercise without an AI account.

**Try 1D NMR in Desktop.** The
[phase exercise](docs/usage.md#try-the-1d-nmr-example) uses a synthetic signal.
Adjust the phase interactively, then use Help & results to check the plot legend.
For this exercise, install the optional NMR plugin (recommended version `0.8.0rc4`).

**Explore the gallery.** In a ready Desktop workspace, choose **Start from a
gallery example…** on the Home screen. In either study panel, choose **+ New study…**
then **Start from → Gallery example**. Search by method, dataset or plugin and import a notebook
into a new study. Search **NMR** or **RMN** for the SpectroChemPy NMR gallery,
including Bruker 1D and 2D examples. Review the code, data and plugin requirements
before running it.

### Compare two MCR-ALS runs

What happens if you stop a fit too early? Try **Augmented MCR-ALS with fixed
reference concentrations**. The notebook generates its own synthetic spectra.

1. Open **Workflow** and check the automatically linked inputs and fit.
   Selecting a step shows its cells without running them.
2. Choose **Clean run…**. This restarts the kernel, clears its variables and
   runs the notebook from the beginning after you confirm.
3. Change `max_iter=200` to `max_iter=10` and repeat **Clean run…**.
4. Open **Compare notebook runs…**. Check the iteration count, convergence
   and reconstruction error alongside the plots. Did either fit converge?

Confirmed workflow runs save code, text, figures and available model summaries
locally. Successful JupyterLab and MCP cell executions in the active study
also save all cell sources (including unexecuted code and Markdown) and
displays from executed cells by default. Compare changes or restore a
separate copy from **Compare notebook runs…**. To exclude these, clear
**Include JupyterLab and MCP runs** below **Compare notebook runs…**.
Use **Save to Project…** to keep selected datasets and observations in **Project**.
See the [walkthrough](docs/usage.md) for links, variants and scientific decisions.

**New Desktop workspaces default to RC.** This selects the latest published
SpectroChemPy release candidate at installation time. For alpha 5 we recommend
`1.5.0rc3`. To reproduce this setup later, choose **Pinned published version**
under **SpectroChemPy source** and enter `1.5.0rc3`. You can still select
**Stable**. Existing workspaces and configurations copied from them keep
their channel choices. Some gallery examples
need additional plugins or external datasets.

## Download alpha 5

**Updating an existing workspace?** Save your work, close JupyterLab and
install alpha 5. Reopen the workspace and check **Settings → Software**.
Select **RC** for SpectroChemPy and, if you use it, NMR. Review the selected
components before applying changes.

> [!IMPORTANT]
> **We have not tested every installer on physical machines.** Automated
> build and launch checks cover
> only part of the installation experience and do not validate scientific
> results. Reports from your own computer are especially valuable, even when
> everything works.

Choose the package for your operating system and processor. Desktop manages
Python for you. Creating a scientific workspace requires an internet connection.

| Platform | Installer |
| --- | --- |
| macOS · Apple Silicon | [DMG](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.2.0-alpha.5/spectrochempy_assistant_0.2.0-alpha.5_mac_arm64.dmg) |
| macOS · Intel | [DMG](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.2.0-alpha.5/spectrochempy_assistant_0.2.0-alpha.5_mac_x64.dmg) |
| Windows · x64 | [EXE](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.2.0-alpha.5/spectrochempy_assistant_0.2.0-alpha.5_win_x64.exe) |
| Windows · ARM64 | [EXE](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.2.0-alpha.5/spectrochempy_assistant_0.2.0-alpha.5_win_arm64.exe) |
| Linux · x64 | [DEB](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.2.0-alpha.5/spectrochempy_assistant_0.2.0-alpha.5_linux_amd64.deb) · [RPM](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.2.0-alpha.5/spectrochempy_assistant_0.2.0-alpha.5_linux_x86_64.rpm) · [AppImage](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.2.0-alpha.5/spectrochempy_assistant_0.2.0-alpha.5_linux_x64.AppImage) |
| Linux · ARM64 | [DEB](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.2.0-alpha.5/spectrochempy_assistant_0.2.0-alpha.5_linux_arm64.deb) |

The Windows installers are unsigned. The macOS apps have an ad hoc signature
and are not notarized. Read the [first-launch instructions](docs/desktop-installers.md#first-opening-macos-and-windows-security-alerts)
and [platform checks and limits](docs/desktop-installers.md#qualification).
See the [alpha 5 release notes and checksums](https://github.com/spectrochempy/spectrochempy_assistant/releases/tag/spectrochempy_assistant-v0.2.0-alpha.5).

### JupyterLab extension only

Download the [alpha 5 extension wheel](https://github.com/spectrochempy/spectrochempy_assistant/releases/download/spectrochempy_assistant-v0.2.0-alpha.5/spectrochempy_assistant_lab-0.2.0a5-py3-none-any.whl).
From the download folder, run this command in a dedicated Python environment
for both JupyterLab and the notebook kernel. We recommend Python 3.13.

```sh
python -m pip install --only-binary=:all: "spectrochempy==1.5.0rc3" ./spectrochempy_assistant_lab-0.2.0a5-py3-none-any.whl
```

This installs the extension and the recommended SpectroChemPy release candidate.

For NMR notebooks, also install the optional plugin in the same environment.

```sh
python -m pip install --only-binary=:all: "spectrochempy==1.5.0rc3" "spectrochempy-nmr==0.8.0rc4"
```

### Test a development build from GitHub

- **Desktop** — Sign in to GitHub and open the
  [Validate Desktop installers](https://github.com/spectrochempy/spectrochempy_assistant/actions/workflows/desktop.yml)
  run for the commit you want to test. Under **Artifacts**, download the
  `desktop-preview-…` archive for your system and processor. Extract it,
  verify the installer's SHA-256 against its `.sha256` file, then install
  and open a separate test workspace.
- **JupyterLab extension** — Use the standalone `spectrochempy_assistant_lab`
  wheel built for that commit. If you have the Git checkout, run
  `python scripts/build_extension.py` from its root. In a dedicated JupyterLab
  server environment, follow the [extension setup](docs/extension.md) using
  the absolute path to the built wheel in place of the release wheel filename.

Include the run link or commit in your feedback. See the [development build
walkthrough](docs/usage.md#test-a-development-build-from-github) for what to do
if an artifact is missing and how to set up a trial with an external agent.

Follow the [setup guide](docs/extension.md#install-in-the-server-environment)
to register the kernel and open your first study. In a notebook, check the
version used by the active kernel.

```python
import spectrochempy as scp
scp.__version__
```

## Help us improve the alpha

Please [share your experience on GitHub](https://github.com/spectrochempy/spectrochempy_assistant/issues/new).
Two kinds of feedback are especially helpful.

- **Installation and first launch.** Tell us your OS version, processor,
  installer filename, whether you upgraded or installed for the first time,
  and whether you could open a study. Include any unexpected prompts or errors.
- **Workflow.** Which example or method did you try? Which steps did the
  Assistant miss or link incorrectly? What would make comparing runs more useful?

Remove private data, credentials and identifying paths from screenshots and logs.

## Optional external agents

Connect a client such as Codex or Claude Code using the
[Desktop settings](docs/usage.md#use-an-external-agent) or the
[local JupyterLab setup](docs/extension.md#study-context-and-local-mcp).
In the independent extension, explicitly share the study notebook before
asking an agent to work on its live contents. Review the data you share and
your provider's usage conditions.

Run history can include sensitive code and outputs. Review what you
archive and share with connected agents.

The optional [scientific agent and MCP Gateway](docs/agent.md) can delegate
a question about one approved study. Install the agent separately and review
the provider, data access and budget before enabling delegation.

## Development status

The `main` branch can evolve beyond the downloadable preview. Published assets
are tied to their release tag. Repository documentation follows `main`. Pulling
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
as `--install`, `--launch` and `--restore-software` remain available.
See [release preparation](docs/releasing.md).

The bundled Stable profile pins SpectroChemPy 1.4.0, JupyterLab
4.6.7 and Python 3.13. Desktop selects RC for new workspaces by default. An exact release, official GitHub revision or local source
checkout can be selected for a new workspace. A 1.5 development installation
must report the actual installed revision; this prototype does not relabel 1.4.
The Assistant application version is independent of the scientific package versions.

## License and acknowledgements

SpectroChemPy Assistant is released under [CeCILL-B](LICENSE). We thank the
Project Jupyter contributors for [JupyterLab Desktop](https://github.com/jupyterlab/jupyterlab-desktop),
whose LabView component powers our notebook window under BSD-3-Clause.

See [third-party notices](THIRD_PARTY_NOTICES.md) for credits and license
texts. In Desktop, choose **Help → About SpectroChemPy
Assistant → Show licenses** to find them offline.

## Documentation

Repository documentation follows `main`. Use the downloadable preview's release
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
Windows and macOS. Consult the release notes and CI for the exact revision,
architecture and limits. Catalogue checks and UI tests do not establish
scientific validity or authenticated provider readiness.
See [validation limits](docs/validation.md).
