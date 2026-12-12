# SpectroChemPy Assistant 0.1.0-beta.3

Experimental prerelease for Assistant Desktop and the independent JupyterLab
extension.

## External agents

- From **Settings → AI connectors**, grant editing and saving, code execution,
  or both to local external agents for the selected workspace. Read-only access
  remains the default. These permissions expire when Assistant closes.
- An authorized agent can insert, update or delete an identified cell in the
  open notebook. The notebook revision guards against concurrent changes.
  Edits use JupyterLab's undo history. Deletion requires explicit confirmation.
- An agent can run an identified code cell and retrieve a previous execution
  outcome using its attempt ID without resubmitting the cell. It can read
  bounded text and PNG output, and inspect live SpectroChemPy datasets and models.
- An explicit save includes manual edits and uses JupyterLab's save mechanism.
  Resolve disk conflicts in JupyterLab. JupyterLab autosave remains active if
  configured in the workspace.

See [working with external agents](../guides-ai.md#work-in-the-live-notebook).
These capabilities require the Desktop MCP connection.

## Downloads

The [release assets](https://github.com/spectrochempy/spectrochempy_assistant/releases/tag/spectrochempy_assistant-v0.1.0-beta.3)
include four Desktop installers, the independent JupyterLab wheel, build
provenance and SHA-256 checksums. The Mac installers use ad-hoc signatures.
See the [independent extension guide](../extension.md) to install the wheel in
the environment running JupyterLab.
