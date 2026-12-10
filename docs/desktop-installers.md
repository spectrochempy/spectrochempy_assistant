# Desktop preview installers

The specialized Desktop application has a separate native packaging path from
the existing Tk configurator. It bundles Electron, the pinned JupyterLab Desktop
LabView and a private Python controller, including Tk and uv. End users do not
need a terminal, Python or Node to open the application. Creating a scientific
workspace still downloads its separate environment through the existing manager.

## Native formats

| System | Preview format | Opening the application |
| --- | --- | --- |
| Ubuntu/Debian Linux x64 | `.deb` | Install with the system package manager, then select **SpectroChemPy Assistant** in the application menu. |
| Windows x64 | NSIS `.exe` | Run the installer; use its Start menu or desktop shortcut. The default installation is per user. |
| macOS, Apple Silicon or Intel | `.dmg` | Open the image, drag **SpectroChemPy Assistant** to Applications, then open it there. |

The existing SCP logo is converted into PNG, multi-size ICO and ICNS containers
for the application, window and native shortcuts. The source logo is currently
150 pixels; the generated large sizes are resampled versions, not new artwork.
The Desktop installer has its own executable and application identity, distinct
from both the standalone configurator and standard JupyterLab Desktop.

Application files and scientific workspaces remain separate. The native
uninstaller removes application files; workspace removal remains the explicit
operation in Workspace settings. Replacing the application keeps the Desktop
profile, studies and original data. The profile intentionally retains the source
prototype's `spectrochempy-assistant-prototype` folder so existing workspace paths
and recovery references remain available. Close the running source application
before opening the installed version, because they share the profile's instance
lock. This does not migrate or copy chat history.

Preview artifacts are **unsigned and not notarized**. A public release still
needs platform signing and distribution qualification. Desktop does not currently
update its own Electron/application files automatically: install the next native
package to replace them. Workspace software channels remain independent.

## Build on the target system

Use Python 3.13 with Tk, Node 24.15.0, Git and the build dependencies. The build
uses the pinned upstream Yarn lockfile, Electron 42.5.0 and electron-builder
26.15.7. It never uses an upstream Conda environment installer. Native packages
must be built on their own system and architecture.

```sh
python -m pip install -e '.[test,build]'
python scripts/desktop.py prepare --upstream /disk/scratch/jld
python scripts/build_desktop.py --upstream /disk/scratch/jld \
  --work-dir /disk/scratch/desktop-build --output desktop-artifacts
```

Use a new/empty work directory and disk-backed `TMPDIR`. The script refuses to
delete an existing build folder. `--dir` produces only an unpacked application
for development; it does not install Linux sandbox integration. SHA256 files and
`desktop-build.json` accompany the native installers. No automatic publication
or credentials are configured by this build.

The `.deb` uses electron-builder's default native menu, sandbox and AppArmor
installation hooks. Sandboxing remains enabled: the installed application never
automatically adds `--no-sandbox`. Do not run it as root or change global Ubuntu
protections. Default-sandbox launch must be checked after actual installation
from an ordinary user session, including on the intended Ubuntu machine.

## Qualification

`Validate Desktop installers` defaults to Ubuntu 24.04 x64. With
`release-candidate` enabled, it also builds natively on Windows 2022 x64 and
macOS 15 on Apple Silicon and Intel. Each job installs the `.deb` or NSIS
package, or copies the app from a mounted DMG, and launches the **installed
binary** with a fresh profile. Linux runs with the default sandbox under Xvfb.
The smoke test removes source-launch environment variables, loads the real Home
page/logo, checks the frozen controller and bundled resources, and creates a
study through the actual Desktop IPC boundary in a disposable inventory venv.
It does not launch a scientific kernel, execute a notebook, submit a model
request, or qualify scientific package installation and rollback. Artifacts and
screenshots are retained separately from the configurator's CI outputs.

Local Linux evidence currently covers building the `.deb`, inspecting its native
menu/icon entries, and launching its unpacked application with a fresh profile.
That local trial explicitly disabled the Chromium sandbox; it does not qualify
the installed Linux sandbox. Check the dedicated workflow results for actual
installed Linux, Windows and macOS build/smoke status at the desired revision.
The older configurator CI does not establish Desktop qualification.

For a disposable local unpacked trial, set `SCPY_JLD_SOURCE` to the prepared
checkout, `SCPY_PACKAGED_BINARY` to the packaged executable,
`SCPY_PACKAGED_FIXTURE_PYTHON` to the build Python and
`SCPY_DESKTOP_SMOKE_OUTPUT` to a new output directory, then run:

```sh
node desktop/packaged-smoke.cjs
```

Only for this explicit test of trusted local content, setting
`SCPY_PACKAGED_TEST_NO_SANDBOX=1` adds the testing switch documented by
[Electron](https://www.electronjs.org/docs/latest/tutorial/sandbox).
The test records whether that switch was used. It is not used by the installer
workflow. The source-development entry point remains documented in
[Desktop](desktop.md).
