# Install and open your workspace

## Open the Desktop application

Install the Electron Desktop preview for your system: Linux `.deb`, `.rpm` or portable
`.AppImage` when available, Windows
NSIS installer or macOS `.dmg`. Open **SpectroChemPy Assistant** from your
applications menu or launch the executable AppImage directly. Python, Node and Tcl/Tk are not required on the user's machine
for the application itself. See [Desktop installers](desktop-installers.md) for
formats, first-opening security alerts and qualification limits.

The Python wheel provides the command-line tools and JupyterLab extension; it
is not an Electron installer. If you also use the historical commands,
`spectrochempy-assistant` and `spectrochempy-setup` open the installed Desktop
when called without arguments. Use `--help` for headless workspace operations.
For a custom Desktop location, set `SCPY_ASSISTANT_DESKTOP` to its executable
or macOS `.app` bundle.

## Create or choose a workspace

1. Select **Workspaces…**, then **New workspace…** for a new scientific environment,
   or choose an existing workspace. Keep workspaces outside cloud synchronization.
2. Select a new or empty local folder and the desired scientific source/version.
3. Choose **Install workspace** and wait for completion. Workspace installation
   downloads the scientific software; it does not install a second graphical app.
4. Open **Settings…** to manage scientific versions, plugins, preferences and software
   restore points. Changes to a running workspace retain
   the explicit save/continue/cancel choices.

## Start a study

Choose **New study** or **Open study…** on Home. Studies contain notebooks,
study notes and results; original measurements may remain outside the workspace.
For a blank new study, **Study options** selects English or French notebook/notes,
an optional external measurements folder and data link, and whether to open
JupyterLab immediately. A link accesses the original folder without making it
read-only; clearing the folder choice returns to the workspace data folder.
To connect an optional external agent, open **Settings → External agents**
and copy the MCP configuration for your client.

For a first exercise, [compare two PCA fits on the same IR series](usage.md#first-comparison-with-the-pca-gallery-example).

See the [application guide](usage.md), [studies and external data](studies.md),
[guides and AI](guides-ai.md) and [maintenance and recovery](management.md).
