# SpectroChemPy Assistant 0.1.0-beta.3

Release candidate for Desktop and the independent JupyterLab extension.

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
