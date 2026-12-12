# Development and CI

See CONTRIBUTING.md in the repository root for local setup. The product has a
pure-Python study engine, an Electron Desktop, an authenticated Jupyter server
extension, and a prebuilt JavaScript JupyterLab sidebar. The generated bridge
wheel bundles the same study engine and guide catalogue. Internal module and
bridge names are retained to support existing prototype workspaces.

## Checks prepared for GitHub Actions

The ci.yml workflow has read-only repository permissions and no publishing step.
On pull requests, documentation is built on Linux. Documentation-only changes
skip the Python, AI-contract and frontend jobs; other changes run Linux tests,
wheel/sdist checks, frontend and Desktop lifecycle unit tests, and AI contracts
without model calls. Unknown paths default to code validation. Main-branch pushes
do not repeat the pull-request runs.

The manual general workflow defaults to Linux. The manual full-profile option
uses the Linux, Windows and macOS matrix and exercises the headless scientific
installation. The retired configurator build/release workflow is no longer shipped.
**Validate Desktop installers** is manual and defaults to Linux. Enable
`release-candidate` to build and test each of the four native installers before
distribution, or to check a change that affects Windows or macOS.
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

On Windows, npm agent commands also receive private Python console entry points
so ACP can find native executables by name. These dispatch to the private
Node/Python programs, retain literal arguments, and are refreshed or removed
during connector maintenance. Existing batch entry points use an explicit
command interpreter for local checks and sign-in. Native regressions exercise
these production paths without contacting an AI provider.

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
