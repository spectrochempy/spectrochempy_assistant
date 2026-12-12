# SpectroChemPy Assistant 0.1.0-beta.2

Experimental prerelease for Desktop and the independent JupyterLab extension.

## Additions

- Desktop provides a local MCP configuration for Codex, Claude Code,
  OpenCode, Mistral Vibe and other stdio clients. A configured client can
  start Assistant, find and open studies, and read saved context and live
  notebook cells and text outputs, including unsaved edits. Explicit study
  handles let conversations read different studies concurrently. See
  [external agent setup](../guides-ai.md#use-an-external-agent-through-mcp).
  ([PR #31](https://github.com/spectrochempy/spectrochempy_assistant/pull/31))

- An experimental independent wheel supplies the study panel, guides and project
  preparation command for standard JupyterLab and JupyterLab Desktop, without
  the Assistant application. See [independent installation](../extension.md)
  for environment selection and the separate optional AI/MCP configuration.
  ([PR #26](https://github.com/spectrochempy/spectrochempy_assistant/pull/26))

## Changes

- Electron Desktop replaces the former Tk configurator. Existing command-line
  entry points open Desktop when called without arguments.
  ([PR #30](https://github.com/spectrochempy/spectrochempy_assistant/pull/30))

## Fixes

- The JupyterLab Home button responds during study startup and preserves
  open notebooks and unsaved edits when returning to Assistant Home. Desktop
  Settings shows **Back to Home** in the workspace bar.
  ([PR #31](https://github.com/spectrochempy/spectrochempy_assistant/pull/31))

- New macOS Desktop builds use an ad-hoc signature to seal the application and
  verify its embedded Electron, Python and uv binaries. Release collection
  requires verification evidence for both Mac targets. This does not provide a
  publisher certificate or notarization; Gatekeeper approval may still be needed.
  Previously downloaded installers are unchanged. Refer to the release assets
  for verification of the Intel and Apple Silicon builds.
  ([PR #29](https://github.com/spectrochempy/spectrochempy_assistant/pull/29))

- Scientific workspace installation and subsequent addition of the AI interface
  now require prebuilt dependency wheels. On macOS x64, including under Rosetta,
  the resolver can select compatible releases instead of trying to compile
  dependencies such as `turbohtml` or `argon2-cffi-bindings` on the user's Mac.
  A rebuilt installer is needed to receive this fix. Source development builds
  and subsequent plugin/software updates remain separate.
  ([PR #25](https://github.com/spectrochempy/spectrochempy_assistant/pull/25))

Dependency availability is checked for the base and AI profiles on all four
release targets, with additional x64 checks for macOS 12 and 27. These checks do
not replace native installation and application testing.

## Downloads

The [GitHub prerelease](https://github.com/spectrochempy/spectrochempy_assistant/releases/tag/spectrochempy_assistant-v0.1.0-beta.2) provides the four Desktop installers, the independent extension wheel,
and build provenance and checksums. Choose the installer for your system
or follow the [extension installation guide](../extension.md). The external
Desktop MCP connection requires the Desktop application.

Install and launch checks cover the packaged application on standard runners.
They leave authenticated AI sessions and scientific workflow validation to
separate trials.
