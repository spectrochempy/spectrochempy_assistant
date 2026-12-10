# Desktop 0.1.0-alpha.1

Experimental native Desktop preview, 10 December 2026.

[Download the prerelease](https://github.com/spectrochempy/spectrochempy_assistant/releases/tag/desktop-v0.1.0-alpha.1).
The repository remains private: downloads require an account with repository
access. This is the specialized Desktop application, separate from the older
`v0.1.0-alpha.1` standalone-configurator draft.

## Choose an installer

| Your platform | Asset | Installation |
| --- | --- | --- |
| Ubuntu/Debian Linux x64 | `SpectroChemPy-Assistant-Desktop-0.1.0-alpha.1-linux-amd64.deb` | Open with the system package manager, then launch SpectroChemPy Assistant from the application menu. |
| Windows x64 | `SpectroChemPy-Assistant-Desktop-0.1.0-alpha.1-win-x64.exe` | Run the installer; use the Start menu or desktop shortcut. The default installation is per user. |
| macOS Apple Silicon (ARM64) | `SpectroChemPy-Assistant-Desktop-0.1.0-alpha.1-mac-arm64.dmg` | Open the image, drag SpectroChemPy Assistant to Applications, then launch it there. |

No Intel Mac Desktop installer is supplied or qualified by this preview. The
application bundles its own controller, Electron and native icons; Python, Node
and a terminal are not required to open it. Scientific environments are installed
and managed separately from the application's Workspace settings.

Close a running source prototype before opening the installed application: both
use the existing Desktop profile. Existing workspaces, notebooks and saved chats
remain in their original locations. Opening a study does not execute its notebook
or submit a chat message. If an old draft recovery file is unavailable, the
application explains Continue/Cancel before opening the study; it does not claim
that the missing draft was restored.

The packages are **unsigned and not notarized**. Windows/macOS may display or
enforce their normal downloaded-application security checks. CI launch from its
own build does not qualify Gatekeeper/SmartScreen on a real downloaded copy.
Report any installation block rather than disabling system protections globally.
Linux package trials use the default Chromium sandbox.

`SHA256SUMS` lists file digests; `build-manifest.json` records platform, dependency,
source and smoke-test provenance. Compare the SHA256 of the file you download
with its entry in SHA256SUMS.

## Included

- One local application for studies, notebooks, native study chats and software
  settings; General, NMR and IRIS guide sources remain shared with the extension.
- Integrated scientific software channels, AI connector management, preferences,
  workspace creation and software recovery.
- Chat/draft restart recovery, safe Quit after external Lab shutdown, and
  handling of completed or unavailable legacy recovery references.
- Separate application and scientific-workspace ownership: removing the
  application is not the Workspace settings action that removes scientific
  software. Original data and study folders are preserved.

## Validation and limits

The released product code is [PR #16](https://github.com/spectrochempy/spectrochempy_assistant/pull/16),
merge `32f1a104c9c99a02e96ab30647ca5fd264514154`. The assets were built and tested
on PR test-merge `72dbe71ccc7622838b574a7316ca17e6c96d752d`; its source tree is
identical to that release commit and independently reviewed head
`493c5a3a7daaca19eee3910698993d96437ab319`.

[Installed-package CI](https://github.com/spectrochempy/spectrochempy_assistant/actions/runs/48597771386)
passed on Ubuntu 24.04 x64 with sandbox enabled, Windows 2022 x64 and macOS 15
ARM64. It checked native installation, Home/logo, the frozen controller/uv and
disposable study creation through actual IPC. All six
[general CI jobs](https://github.com/spectrochempy/spectrochempy_assistant/actions/runs/48597771459)
also passed. Linux fixture trials separately exercised embedded Lab, native chat
draft restoration and guarded Quit across three application processes without
executing notebooks or submitting model requests.

Full scientific workflows, actual software replacement/rollback, crash recovery,
authenticated provider sessions, Finder/Dock/taskbar appearance and real-user
download/security behavior still need qualification. AI/chat frontend singleton
version warnings and upstream logging/CSP/graphics messages remain under review.
The welcome-page redesign, themes and News/Help are not part of this preview.
