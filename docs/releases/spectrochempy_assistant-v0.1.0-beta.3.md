# SpectroChemPy Assistant 0.1.0-beta.3

Release candidate for Desktop and the independent JupyterLab extension.

## Try the included FTIR example

Once your workspace is installed, you can compare two PCA fits without
downloading a notebook, supplying measurements or connecting an AI account.

1. In Desktop Home choose **Preview demo** or **Help & resources → Example
   study**, then **Copy to my workspace**. In standalone JupyterLab choose
   **Create FTIR example…** in Assistant Home. Create the study.
2. In **Workflow**, choose **Review workflow** then **Add workflow**.
   Review the code and select **Run notebook… → Archive and run** above
   the tabs. If you dismissed the offer, **Clean run…** restarts the
   kernel and runs all cells after confirmation.
3. In the notebook change `n_components=2` to `n_components=3`.
   Choose **Run remaining cells…** and confirm the fit and two plots.
4. Open **Fit 1** in **Workflow** and choose **Compare PCA runs…**.
   The third component explains about 4.6% of the variance in these
   synthetic spectra. The PC1/PC2 scores can look very similar.
   Use **Study notes** to explain whether you would keep the third component.

## External agents

- External MCP clients can edit, execute and explicitly save the live notebook.
  Desktop grants editing and execution separately for each workspace. The agent
  addresses the chosen study with its study handle and uses stable cell IDs and
  revision checks. Deleting a cell requires native confirmation. Separate
  conversations can work with separate studies. See
  [external agent setup and notebook operations](../guides-ai.md).
- Agents can retrieve bounded text and PNG outputs, and inspect live
  SpectroChemPy datasets and models in the notebook's kernel.
  [PR #33](https://github.com/spectrochempy/spectrochempy_assistant/pull/33)

## Notebook-first studies

- Desktop and the independent JupyterLab extension remove the Assistant's
  built-in chat and provider settings. Desktop keeps **Settings → External
  agents**. The JupyterLab panel keeps study navigation, notebooks, notes,
  original data access, adapted guides, steps and the selected source.
- Earlier conversation files, draft recovery records and provider settings
  remain in the workspace. Open an existing workspace once from updated Desktop
  or with `spectrochempy-assistant --launch WORKSPACE` before using its
  generated OS shortcut. Assistant disables its former managed chat components
  during the migrated launch and keeps the original packages installed.
  [PR #34](https://github.com/spectrochempy/spectrochempy_assistant/pull/34)

## Distribution and validation

The candidate targets Linux and Windows (x64 and ARM64), macOS Apple Silicon and macOS
Intel. The independent JupyterLab wheel has Python version `0.1.0b3`.
The release collector records the source revision, installation-test evidence
for eight Desktop packages (including the Linux x64 RPM and AppImage),
and SHA-256 checksums for the packages and extension. macOS packages use an ad hoc seal.
See [Desktop installation](../desktop-installers.md) and
[independent extension installation](../extension.md).

Development trials on macOS Intel exercised two study handles through MCP,
live editing and execution, guarded saving, and notebook recovery after
upgrading a disposable beta 2 workspace. Packaged smoke checks cover installation
and startup on each target. Scientific workflow validation and authenticated
provider testing have separate qualification.
