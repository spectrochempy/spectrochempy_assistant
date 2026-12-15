# SpectroChemPy Assistant 0.2.0 — Alpha 2

**For evaluation only.** Workflow is an early prototype. Expect substantial
changes. Use copies of your data, keep independent backups and verify
scientific results before drawing conclusions.

## Try it without AI

1. Open the included FTIR example. Review the linked workflow steps and
   choose **Run notebook…**. Change the PCA component count from two to
   three and run the remaining cells.
2. Open **Compare notebook runs…** and select **Changes only**. You can
   also add a cell or remove one before a run. Compare the code and plots,
   then restore either version as a separate notebook if needed.
3. Use **Save to Project…** with trial details to keep a selected run
   beyond the rolling history. Look for **NMR** in the gallery to explore
   examples from the NMR plugin.

## Changes since alpha 1

- Workflow recognizes more analysis and processing steps. Inspect calls in
  a dense Python cell and preview how to organize a cell or a notebook.
- New run records include the order and source of all cells, including
  unexecuted code and Markdown. Only executed cells supply results. Review
  sensitive content before running. Agents with study access can read history.
  Restored copies omit outputs, metadata and attachments.
- Desktop offers **Quit without saving**. Previously saved changes, including
  autosaves, remain on disk. Windows software updates have improved backup
  and rollback checks. Find licenses and credits under **Help → About**.
- The optional scientific MCP Gateway supports Ollama locally or at an
  explicitly approved private network endpoint. The scientific MCP client
  waits up to 90 seconds for its launcher by default. Adjust the wait with
  `--mcp-startup-timeout`.

## Installation and feedback

Choose the installer matching your system and processor. The separate
JupyterLab extension is `spectrochempy_assistant_lab-0.2.0a2-py3-none-any.whl`.
The macOS application is ad hoc signed and not notarized. Windows installers
are unsigned. **We have not tested every installer on physical machines.**
Please report your OS, processor, installer, first launch and workflow experience.
Remove private paths, data and credentials before sharing reports.
