# Unreleased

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

## Fixes

- The JupyterLab Home button responds during study startup and preserves
  open notebooks and unsaved edits when returning to Assistant Home. Desktop
  Settings shows **Back to Home** in the workspace bar.
  ([PR #31](https://github.com/spectrochempy/spectrochempy_assistant/pull/31))

- New macOS Desktop builds use an ad-hoc signature to seal the application and
  verify its embedded Electron, Python and uv binaries. Release collection
  requires verification evidence for both Mac targets. This does not provide a
  publisher certificate or notarization; Gatekeeper approval may still be needed.
  Previously downloaded installers are unchanged. Native Intel and Apple Silicon
  builds and first-opening checks remain necessary before shipping this change.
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
