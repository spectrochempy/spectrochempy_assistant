# Development and CI

See CONTRIBUTING.md in the repository root for local setup. The product has a
pure-Python study engine, a Tk configurator, an authenticated Jupyter server
extension, and a prebuilt JavaScript JupyterLab sidebar. The generated bridge
wheel bundles the same study engine and guide catalogue. Internal module and
bridge names are retained to support existing prototype workspaces.

## Checks prepared for GitHub Actions

The ci.yml workflow has read-only repository permissions and no publishing step.
It prepares these checks on Ubuntu 24.04, Windows 2022 and macOS 15:

1. Install test/build dependencies with Python 3.13, then run unit/GUI tests
   (Xvfb on Linux) and preserve JUnit results.
2. Build the Python wheel and sdist; inspect the wheel for all 24 guides,
   backend sources and prebuilt frontend, install it in a fresh venv and check
   both command entry points.
3. Build the native installer on each OS and run its GUI smoke test. Upload
   artifacts for inspection, not as a release.

Separate jobs build Sphinx HTML with warnings treated as errors and rebuild the
frontend from its npm lockfile. An additional Linux job installs the optional AI
profile from the bundled manifest and checks native MCP discovery, browser
routing and configuration precedence without signing in or calling a model.
The manual **Full scientific profile** option
runs a native installer end-to-end on all three systems: private Python and
scientific packages, starter execution in a fresh kernel, creation of a study
with external data, guide availability, then uninstall with preservation checks.
These downloads are intentionally separate from normal unit checks. No AI login
or paid model invocation is part of CI. Runner architecture is recorded with each
artifact; a macOS ARM build is not an Intel macOS validation.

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
