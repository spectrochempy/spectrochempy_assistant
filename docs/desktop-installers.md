# Desktop preview installers

The Desktop application is the graphical interface. It bundles Electron, the
pinned JupyterLab Desktop LabView and a private headless Python controller with uv. End users do not
need a terminal, Python or Node to open the application. Creating a scientific
workspace still downloads its separate environment through the existing manager.

## Native formats

Beta 3 provides eight installers. Automated checks cover package creation
and application startup. We have not tested every installer on physical
machines. Please [report your experience](https://github.com/spectrochempy/spectrochempy_assistant/issues/new)
with your OS version, processor and installer filename.

| System | Preview format | Opening the application |
| --- | --- | --- |
| Ubuntu/Debian Linux x64 | `.deb` | Install with the system package manager, then select **SpectroChemPy Assistant** in the application menu. |
| Ubuntu Linux ARM64 | `.deb` | Choose the ARM64 package for a 64-bit ARM system. |
| Fedora x64 | `.rpm` | Open with the software manager or run `sudo dnf install ./filename.rpm` using the downloaded file name. |
| Linux x64 portable preview (when listed in the release) | `.AppImage` | Save in a permanent folder, allow execution in file properties and open the file. |
| Windows x64 or Windows 11 ARM64 | NSIS `.exe` | Select the matching processor architecture, run the installer and open its Start menu shortcut. The default installation is per user. |
| macOS, Apple Silicon or Intel | `.dmg` | Open the image, drag **SpectroChemPy Assistant** to Applications, then open it there. |

The existing SCP logo is converted into PNG, multi-size ICO and ICNS containers
for the application, window and native shortcuts. The source logo is currently
150 pixels; the generated large sizes are resampled versions, not new artwork.
The Desktop installer has its own executable and application identity, distinct
from standard JupyterLab Desktop.

Application files and scientific workspaces remain separate. The native
uninstaller removes application files; workspace removal remains the explicit
operation in Workspace settings. Replacing the application keeps the Desktop
profile, studies and original data. The profile intentionally retains the source
prototype's `spectrochempy-assistant-prototype` folder so existing workspace paths
and recovery references remain available. Close the running source application
before opening the installed version, because they share the profile's instance
lock.

Preview artifacts have **no publisher certificate and are not notarized**.
New macOS builds use an ad-hoc signature to seal the complete `.app`, including
Electron helpers and the private Python/uv controller. This checks integrity,
not the publisher's identity, and does not remove Gatekeeper's first-opening
approval. Earlier published previews retain their original signing state;
this build change does not alter downloaded copies. Follow the first-opening
procedures below if the system warns that the developer or application is
unrecognized. Publisher signing, notarization and downloaded-app qualification remain
distribution work. Desktop does not currently
update its own Electron/application files automatically: install the next native
package to replace them. Workspace software channels remain independent.

## First opening: macOS and Windows security alerts

Use these procedures only for a copy downloaded from the project's
[GitHub releases](https://github.com/spectrochempy/spectrochempy_assistant/releases)
that you trust. Choose the asset matching your system and architecture; on macOS,
use ARM64 for Apple Silicon and x64/x86_64 for Intel. Release checksums can help
check download integrity, but do not replace a publisher signature.

### macOS: Open Anyway

On both Intel and Apple Silicon Macs, macOS may say that the developer cannot be
verified or that Apple cannot check the application for malicious software.

1. Open the downloaded `.dmg` and drag **SpectroChemPy Assistant** into
   **Applications**.
2. Open **SpectroChemPy Assistant** from **Applications** once. If macOS blocks
   it with an unverified-developer warning, dismiss the alert without moving the
   application to the Trash.
3. Open the Apple menu → **System Settings → Privacy & Security**
   (**Réglages système → Confidentialité et sécurité**).
4. Scroll to the **Security** section and find the notice about the blocked
   application. Click **Open Anyway** (**Ouvrir quand même**).
5. Confirm with **Open** (**Ouvrir**) and authenticate if macOS asks.

macOS saves an exception for that application, so subsequent launches can use
the normal application icon. An updated copy may prompt again. The labels above
are for recent macOS versions; older versions use **System Preferences →
Security & Privacy**. See [Apple's opening instructions](https://support.apple.com/en-us/102445).

This procedure addresses an unidentified developer or missing notarization. If
the warning instead says that the app is damaged or will harm the computer, stop
and report the exact message rather than treating it as the same alert.

### Windows: More info, then Run anyway

Microsoft Defender SmartScreen may show **Windows protected your PC**
(**Windows a protégé votre ordinateur**) when opening the downloaded `.exe`.

1. Open the downloaded SpectroChemPy Assistant installer.
2. In the SmartScreen window, click **More info**
   (**Informations complémentaires**).
3. Check that the application filename matches the installer you downloaded,
   then click **Run anyway** (**Exécuter quand même**).
4. Complete the installer, then open **SpectroChemPy Assistant** from its Start
   menu entry or desktop shortcut.

This option is not always available: Windows 11 **Smart App Control** or an
organization's security policy can block an unsigned application. If there is no
**Run anyway** option, report the exact message and, on a managed computer,
contact your IT administrator. See
[Microsoft's SmartScreen documentation](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation).

On either platform, an institution-managed computer may prevent exceptions.
These procedures authorize this particular application; they do not require
disabling Gatekeeper, Microsoft Defender or Smart App Control globally.

## Build on the target system

Use Python 3.13, Node 24.15.0, Git and the build dependencies. The build
uses the pinned upstream Yarn lockfile, Electron 42.5.0 and electron-builder
26.15.7. It never uses an upstream Conda environment installer. Native packages
must be built on their own system and architecture.

```sh
python -m pip install -e '.[test,build]'
python scripts/desktop.py prepare --upstream /disk/scratch/jld
python scripts/build_desktop.py --upstream /disk/scratch/jld \
  --work-dir /disk/scratch/desktop-build --output desktop-artifacts
```

On Linux x64 the default is a Debian package. Pass `--rpm` for Fedora (requires
`rpmbuild`) or `--appimage` for the portable image. Build the ARM64 packages
on the corresponding ARM64 hosts with native Python and Node.

Use a new/empty work directory and disk-backed `TMPDIR`. The script refuses to
delete an existing build folder. `--dir` produces only an unpacked application
for development; it does not install Linux sandbox integration. SHA256 files and
`desktop-build.json` accompany the native installers. No automatic publication
or credentials are configured by this build.

The macOS build explicitly selects electron-builder's ad-hoc identity (`-`),
keeps hardened runtime and strict verification enabled, and disables
notarization. The pinned builder supplies its Electron entitlements, including
library loading needed by ad-hoc code. Its signer processes nested code before
sealing the app. A separate read-only check requires an ad-hoc signature with
sealed resources and verifies every embedded Mach-O, including code under
`Contents/Resources/controller`. It runs again on the application copied from
the mounted DMG, before the installed smoke test. Verification failure stops
the build or installation trial; it never re-signs a damaged artifact.

The build manifest distinguishes `signed` (the macOS ad-hoc seal),
`publisher_signed` and `notarized` (both false), and records `macos_signing`
with the verification result and native-file count. Release collection rejects
Mac builds without this evidence. Intel and Apple Silicon must each pass the
native workflow before shipping this change. A successful runner smoke does
not establish Gatekeeper behavior after a browser download on a user's Mac.
See [Electron signing](https://www.electronjs.org/docs/latest/tutorial/code-signing)
for the separate Developer ID and notarization path. This ad-hoc change requires
no Apple account or certificate and adds no Windows publisher signature.

The `.deb` installs English and French AppStream metadata under
`/usr/share/metainfo/`. A local installation does not guarantee a listing in
Ubuntu App Center. When preparing a release, add the new version and date
at the top of the release list in
`desktop/org.spectrochempy.assistant.desktop.metainfo.xml`.
The Ubuntu 24.04 installer job validates the installed file with AppStream.

The `.deb` uses electron-builder's default native menu, sandbox and AppArmor
installation hooks. Sandboxing remains enabled: the installed application never
automatically adds `--no-sandbox`. Do not run it as root or change global Ubuntu
protections. Default-sandbox launch must be checked after actual installation
from an ordinary user session, including on the intended Ubuntu machine.

## Portable Linux preview

Use the native package for Desktop MCP configuration. The AppImage controller
path changes between launches, so copying client configuration is unavailable.
The published beta 2 `.deb` needs glibc 2.38 or newer. Beta 3
targets older systems including Debian 12 and Ubuntu 22.04.

The AppImage requires FUSE 2, a desktop session and a working Chromium
sandbox. If execution is blocked,
keep system protections enabled. Report the distribution and error message.
Compatibility with other distributions needs testing on each target.

Updates checks for the same package format. After verification, choose
**Show AppImage in folder**, move the new file to a permanent folder, quit
Assistant and launch the new file. Keep the previous image until you have
checked the new version. Removing an image leaves workspaces and studies intact.

## Qualification

`Validate Desktop installers` builds the x64 `.deb` on Ubuntu 22.04 to keep the
embedded Python compatible with Debian 12. It runs the installed application
on Ubuntu 22.04 and 24.04 using the same package. Debian 12 and 13
containers install that same `.deb`, check linked libraries and run the frozen
controller as an ordinary user. These containers do not exercise the GUI.

The full release matrix also targets Ubuntu 22.04 x64 (AppImage), Ubuntu
22.04 ARM64, Windows Server 2022 x64, Windows 11 ARM64 and macOS 15 on
Apple Silicon and Intel. Windows 11 x64 requires a separate check. ARM jobs
check scientific package availability using prebuilt Python wheels.

For the x64 RPM, a Fedora container installs the package with DNF, checks
linked libraries and runs the controller. A separate GUI check launches the
extracted RPM payload under Ubuntu 22.04. A Fedora desktop session and other
RPM distributions still need separate trials.

Consult the run and its manifest for actual results. Linux GUI checks use the
default sandbox under Xvfb.
The smoke test removes source-launch environment variables, loads the real Home
page/logo, checks the frozen controller and bundled resources, and creates a
study through the actual Desktop IPC boundary in a disposable inventory venv.
It does not launch a scientific kernel, execute a notebook, submit a model
request, or qualify scientific package installation and rollback. Artifacts and
screenshots are retained with the Desktop CI outputs.

Local Linux evidence currently covers building the `.deb`, inspecting its native
menu/icon entries, and launching its unpacked application with a fresh profile.
That local trial explicitly disabled the Chromium sandbox; it does not qualify
the installed Linux sandbox. Check the dedicated workflow results for actual
installed Linux, Windows and macOS build/smoke status at the desired revision.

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

## Optional Windows 11 desktop check

A tester with Windows 11 x64 (23H2 or newer) and Windows Sandbox enabled can
run this offline check. The [Windows Sandbox configuration guide](https://learn.microsoft.com/en-us/windows/security/threat-protection/windows-sandbox/windows-sandbox-configure-using-wsb-file)
describes the required folder mapping.

1. In File Explorer, open `%USERPROFILE%` and create an empty `AssistantTrial`
   folder. Put only the Windows x64 installer and `SHA256SUMS` from the same
   trusted release in it. Keep the original file names.
2. Open [AssistantTrial.wsb](https://github.com/spectrochempy/spectrochempy_assistant/blob/main/scripts/AssistantTrial.wsb)
   from the source checkout or download the raw file. Double-click it on the host.
   The folder is mapped read-only. Network and clipboard access are disabled.
3. Wait for the result in PowerShell. The trial verifies the checksum, runs
   silent setup inside the sandbox, checks the frozen controller and waits for
   a responsive application window. Confirm that Home and its logo are visible.
   Report the Windows version, installer name, result and any error text.
   Close Windows Sandbox to discard the trial.

This checks startup in a disposable Windows guest. Interactive setup, host
download warnings, scientific downloads and in-place upgrades need separate
trials. Never share credentials, notebooks or personal files with this test.
