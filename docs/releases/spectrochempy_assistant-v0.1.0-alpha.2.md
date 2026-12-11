# spectrochempy_assistant 0.1.0-alpha.2

Experimental application preview. The JupyterLab extension and guided workflows
remain under development; this is an alpha, not a finished scientific assistant.

[Downloads and publication status](https://github.com/spectrochempy/spectrochempy_assistant/releases/tag/spectrochempy_assistant-v0.1.0-alpha.2).

## Install

| Platform | Asset |
| --- | --- |
| Ubuntu/Debian Linux x64 | `spectrochempy_assistant_0.1.0-alpha.2_linux_amd64.deb` |
| Windows x64 | `spectrochempy_assistant_0.1.0-alpha.2_win_x64.exe` |
| macOS Apple Silicon | `spectrochempy_assistant_0.1.0-alpha.2_mac_arm64.dmg` |
| macOS Intel | `spectrochempy_assistant_0.1.0-alpha.2_mac_x64.dmg` |

Install the `.deb` with the system package manager, run the Windows installer,
or open the DMG and drag SpectroChemPy Assistant to Applications. Close the
running application before replacing it. The application opens without an
existing Python or Node installation; creating a scientific workspace downloads
its own Python and scientific packages. Workspaces and research data remain
separate from application files.

Packages are unsigned and macOS packages are not notarized. Real downloaded-app
security behavior is not established by CI. Do not disable system protections
globally to launch this preview. Compare the downloaded asset's SHA256 with
`SHA256SUMS`; `build-manifest.json` records its source and build/smoke provenance.

## Included

- Desktop Home with studies, workspace selection, synthetic FTIR preview and
  System/Light/Dark themes.
- Integrated scientific software, AI connectors, preferences and recovery settings.
- Gallery browsing and import of published notebooks into an editable study;
  outputs are cleared and required external data must be supplied separately.
- Assistant Home within JupyterLab, plus a compact sidebar with open tabs and
  running sessions in the file browser. The full layout remains selectable.
- Study notebooks and notes, linked external data, native study chats and
  editable workflow-guide context. Opening a study sends no AI message and
  executes no notebook cell.
- Explicit save/continue/cancel choices for managed shutdown and restart.

AI is optional. Installed connectors and remembered agent selection do not prove
provider authentication or scientific correctness. Guides are starting points,
not universally validated protocols. The guided workflow simplification and
local feedback interface in the roadmap are not included.

## Validation and limits

Publication requires the normal PR checks and independent review, plus four
native build/install/launch jobs for the exact release source. The release page
records the actual run and commit; no successful alpha.2 run is claimed merely
by preparing these notes. A failed or incomplete build remains unpublished.

The native smoke checks cover Home/logo, the bundled controller and disposable
study creation through IPC. They do not execute scientific notebooks or submit
authenticated model messages. Full scientific workflows, actual software
replacement/rollback, crash recovery and real-user security prompts still need
qualification. Keep independent backups and inspect results.

Application updates and scientific-workspace updates are separate. No PyPI or
scientific-package publication is part of this preview.
