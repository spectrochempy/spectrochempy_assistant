# SpectroChemPy Assistant credits

SpectroChemPy Assistant is developed by the SpectroChemPy contributors.
The project's own code is distributed under [CeCILL-B](LICENSE).
Third-party components retain their own copyrights and terms.

## Notebook and application

- **JupyterLab Desktop** supplies LabView and its supporting code. Copyright
  (c) 2015-2024 Project Jupyter Contributors. All rights reserved.
  [BSD-3-Clause, pinned source](https://github.com/jupyterlab/jupyterlab-desktop/blob/9107ff402a715a38eb82fc04e62a8802614b0b37/LICENSE).
  We ship the full notice, conditions and disclaimer in `upstream/LICENSE`
  inside the application and in the credits folder as `JupyterLab-Desktop.txt`.
  SpectroChemPy Assistant is an independent project.
- **Electron** provides the application runtime. See
  [Electron's MIT license](https://github.com/electron/electron/blob/v42.5.0/LICENSE)
  and the accompanying notices for Chromium and its dependencies.
  The credits folder contains `Electron.txt` and `LICENSES.chromium.html`.
- **JupyterLab extension** bundles JavaScript dependencies. The extension's
  `static/third-party-licenses.json` contains the generated notices. The
  separate extension wheel includes this file and the Assistant license.

## Local controller

- [CPython](https://docs.python.org/3.13/license.html) runs the controller.
  See `Python.txt` for the Python Software Foundation license, license history
  and additional notices.
- [uv](https://github.com/astral-sh/uv/tree/0.13.13) manages workspace
  environments. Its distribution includes both MIT and Apache-2.0 terms.
- [PyInstaller](https://pyinstaller.org/en/stable/license.html) freezes the
  controller. Its license includes an exception for distributing applications.
- The credits folder also includes the package notices for packaging,
  certifi and the MCP Python SDK. Python package folders include the version
  used at build time.

## Scope

This index covers the principal components. Other dependencies may provide
additional notices in their own directories. Workspace installations of
SpectroChemPy, plugins, JupyterLab and optional external agents are separate
distributions with their own terms.

The credits folder is available from **Help → About SpectroChemPy Assistant**
in Desktop builds that include this feature. For older builds, including
0.2.0-alpha.1, consult the linked sources and the notices in the distribution.
