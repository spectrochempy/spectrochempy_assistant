# SpectroChemPy Assistant 0.2.0 — Alpha 4

**For demonstration only. Do not use in production.** Workflow is an early prototype. Expect substantial
changes. Use copies of your data, keep independent backups and verify
scientific results before drawing conclusions.

## What to try

- Try **Help & resources → 1D NMR example · Adjust phase** in Desktop.
  Adjust the phase of a synthetic spectrum, update the notebook and rerun
  the plot. Can you spot the deliberately incorrect legend? Open
  **Help & results** to check it.
- Select a workflow step to find its notebook cell. Use **Help & results**
  to explore the method and inspect available results, including convergence
  diagnostics for MCR-ALS.
- Use **Add method…** to create an NMR experiment, transform a signal or
  correct its phase. Review the generated code before running it.

## Scientific software

We recommend SpectroChemPy `1.5.0rc3` and, for the NMR exercise, the optional
`spectrochempy-nmr` plugin `0.8.0rc4`. Desktop installs these packages in the
workspace. **RC** follows the latest published release candidate. Existing
workspaces keep their channel choices. Review them under **Settings → Software**.

## Installation and feedback

Choose the installer matching your system and processor. The separate
JupyterLab extension is `spectrochempy_assistant_lab-0.2.0a4-py3-none-any.whl`.
The macOS application is ad hoc signed and not notarized. Windows installers
are unsigned. **We have not tested every installer on physical machines.**
Please report your OS, processor, installer, first launch and workflow experience.
Remove private paths, data and credentials before sharing reports.
