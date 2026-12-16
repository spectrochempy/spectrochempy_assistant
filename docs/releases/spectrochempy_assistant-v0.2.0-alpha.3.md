# SpectroChemPy Assistant 0.2.0 — Alpha 3

**For evaluation only.** Workflow is an early prototype. Expect substantial
changes. Use copies of your data, keep independent backups and verify
scientific results before drawing conclusions.

## Workspace update fixes

- Desktop can now update an alpha 1 workspace from Home before you open a
  study. It backs up the recognized launcher before migrating it. If the
  launcher was customized, the update stops and leaves it unchanged.
- On macOS, **Latest** can use Git from the standalone Command Line Tools
  when the selected Xcode cannot start Git. This leaves your system settings
  unchanged.

## Retrying an update

Save your work and close JupyterLab and any running workspace kernels.
Install the alpha 3 Desktop application, reopen your existing workspace
and choose **Settings → Updates → Check now**. Review the selected packages
before installing. You can keep your studies and your current update channels.

These fixes ship with Desktop. Installing the standalone JupyterLab extension
alone will not update the Desktop controller.

## Installation and feedback

Choose the installer matching your system and processor. The separate
JupyterLab extension is `spectrochempy_assistant_lab-0.2.0a3-py3-none-any.whl`.
The macOS application is ad hoc signed and not notarized. Windows installers
are unsigned. **We have not tested every installer on physical machines.**
Please report your OS, processor, installer, first launch and workflow experience.
Remove private paths, data and credentials before sharing reports.
