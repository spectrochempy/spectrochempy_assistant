# Scientific MCP diagnostic

`spectrochempy-agent doctor` checks the local Assistant MCP launcher, lists the
tools it advertises, and verifies that the application or project allows access.
The diagnostic needs no internet connection, AI provider, or API key. The
advertised tools describe the server surface. Permissions and live notebook sharing are
checked separately by Assistant.

From the Assistant checkout, install the optional client in a Python environment:

```sh
python -m pip install '.[agent]'
```

For a local Assistant wheel, append `[agent]` to its path in the install command.

## Assistant Desktop

Export **Other MCP client** from **Settings → External agents**, save the JSON
locally and pass its path explicitly:

```sh
spectrochempy-agent doctor --mcp-config '/path/to/assistant-mcp.json'
```

The command displays the launcher and its arguments for review. Proceed only
with an export you trust. On Windows, open Desktop before running the diagnostic.
On macOS and Linux, connecting can start Desktop, which follows its usual update
preferences. Select a workspace in Desktop and enable external agents first.

## Independent JupyterLab project

Install the [Lab MCP extra](extension.md#study-context-and-local-mcp) in the
project environment and enable MCP there. For live mode, open that project's
workspace in JupyterLab. Add `--saved-only` to connect without JupyterLab.

```sh
spectrochempy-agent doctor --project '/path/to/project' \
  --project-launcher '/path/to/env/bin/spectrochempy-assistant-project' --saved-only
```

`--project-launcher` can be omitted when the installed executable is on `PATH`.
Use the executable's absolute path when the Lab environment differs from the
client's. For unattended checks, `--yes` authorizes the displayed launcher.

Pass `--study-id` with an exact ID obtained from `list_studies` to check a
specific study. In Desktop, this checks the study list without switching the
active notebook. In independent live mode, the diagnostic reports whether the
notebook is uniquely shared, unshared, or shared in multiple views. Use a current
Lab extension for this per-study sharing check. The diagnostic reads neither
notebook cells nor kernel state. Ctrl-C closes the diagnostic and its MCP subprocess.
