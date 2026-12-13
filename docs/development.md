# Development and CI

See CONTRIBUTING.md in the repository root for local setup. The product has a
pure-Python study engine, an Electron Desktop, an authenticated Jupyter server
extension, and a prebuilt JavaScript JupyterLab sidebar. The generated bridge
wheel bundles the same study engine and guide catalogue. Internal module and
bridge names are retained to support existing prototype workspaces.

## Checks prepared for GitHub Actions

The ci.yml workflow has read-only repository permissions and no publishing step.
On pull requests, documentation is built on Linux. Documentation-only changes
skip the Python and frontend jobs; other changes run Linux tests,
wheel/sdist checks, frontend, Desktop lifecycle and MCP contract tests
without model calls. Unknown paths default to code validation. Main-branch pushes
do not repeat the pull-request runs.

The manual general workflow defaults to Linux. The manual full-profile option
uses the Linux, Windows and macOS matrix and exercises the headless scientific
installation. The retired configurator build/release workflow is no longer shipped.
**Validate Desktop installers** runs only on manual dispatch. Reserve
`release-candidate` for release preparation. It builds and collects all eight
packages. For targeted diagnostics leave it off and choose a single trial
or `additional` for the RPM and both ARM64 additions. The default `deb` trial
also checks the Ubuntu 22.04 x64 package on Ubuntu 24.04 and Debian 12/13.
See [installer qualification](desktop-installers.md#qualification).
No authenticated AI call is part of CI.

For an equivalent Linux full-profile test after a native build:

```sh
python scripts/smoke_install.py --binary dist/SpectroChemPy-Assistant-linux-x86_64.run
```

It creates a temporary profile, makes no desktop shortcut, and cleans it up on
exit. Choose disk-backed TMPDIR where the default temporary filesystem is small.
The full profile downloads public dependencies and needs network access.

## Native build limits

PyInstaller does not cross-build a Windows/macOS application on Linux. Each
native runner builds its own artifact. Native executables use the same Python
sources, while private runtimes and launchers are platform-specific. CI does not
provide code signing, notarization, release upload or RTD publication. Do not
infer scientific correctness from a GUI smoke test.

## MCP and editor adapters

The saved-study MCP operations use the existing study files, guide service and
active-context validation. They preserve study identifiers, data links and
adaptations across editors. The independent CLI's saved-only mode calls these
services without a JupyterLab server. The Python wheel still depends on Jupyter
because it also installs the extension and its existing HTTP handlers.

The shared stdio MCP registration exposes the available capabilities. Desktop
keeps its transport and workspace settings tools. The independent project
transport uses a revocable per-project grant. Its JupyterLab adapter routes live
operations to one explicitly shared document and refuses an ambiguous or missing
browser. A live response never substitutes the saved notebook for its draft.

The modules under `editor-adapters/jupyterlab/` are shared by embedded and
independent Lab. They depend on the JupyterLab document, shared model and kernel
contracts. The standalone command palette and dialogs live in the Lab frontend.
Neither the shared scientific files nor the MCP tool definitions require those
commands to exist. A future editor can supply a different live adapter.

## Bundled user help

`docs/usage.md` is the shared source for the Sphinx user guide and the Help entry
in JupyterLab. `python scripts/build_save_bridge.py` also generates the standalone
`src/scpy_installer/assets/assistant-help.html` used by Desktop before any
workspace or server exists. Commit the Markdown and rebuilt assets together.
The HTML renderer is a pinned build dependency; normal users need neither Node
nor a Markdown renderer. Rebuild only this HTML with `node scripts/build_user_help.mjs`
after installing the frontend lockfile. No Assistant RTD production URL is assumed.

```{toctree}
:hidden:

external-agent-prototype
```
