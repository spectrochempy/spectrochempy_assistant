# SpectroChemPy Assistant 0.2.0 — Alpha 5

**Experimental preview for demonstration and feedback.** Use copies of
your studies and verify scientific results. Workflow is still evolving and
should stay out of production work.

## What changed

- MCP clients can read recorded Project trials, decisions and their references.
  [PR #72](https://github.com/spectrochempy/spectrochempy_assistant/pull/72)
- The 1D NMR phase tool reminds you to check the plot legend after an edit.
  Contextual help explains when a standard overlay can omit `.real`.
  [PR #73](https://github.com/spectrochempy/spectrochempy_assistant/pull/73)
- The user guide explains how to download a development installer from GitHub
  Actions or try a standalone extension built from a specific commit.
- The Debian package includes English and French AppStream metadata.
  [PR #66](https://github.com/spectrochempy/spectrochempy_assistant/pull/66)

## Try the FTIR study with an external agent

Copy the included FTIR example to a test workspace, compare two PCA runs and
record the chosen result in Project. Start with a read-only MCP client and
check whether it finds the saved evidence for that choice. On a copy of the
study, enable notebook editing and execution as needed to try an alternative.
The [external agent guide](https://github.com/spectrochempy/spectrochempy_assistant/blob/main/docs/guides-ai.md#use-an-external-agent-through-mcp)
covers connection and permissions. Comparing Claude Code and Codex is a
trial to carry out with this release.

## Install

Choose the installer matching your system and processor. The separate
JupyterLab extension is `spectrochempy_assistant_lab-0.2.0a5-py3-none-any.whl`.
The recommended trial versions are SpectroChemPy `1.5.0rc3` and optional NMR
`0.8.0rc4`. Desktop's **RC** channel follows the latest published release
candidate.

The macOS application has an ad hoc signature and is not notarized. Windows
installers are unsigned. **We have not tested every installer on physical
machines.** Please report your operating system, processor, installer and
what happened on first launch.
