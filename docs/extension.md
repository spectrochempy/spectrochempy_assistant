# Install the JupyterLab extension independently

This experimental path uses standard JupyterLab or JupyterLab Desktop. The
SpectroChemPy Assistant application is not required. You manage the Python
environment and its updates yourself. The application remains an alternative
with guided environment setup and software management.

Download the experimental extension wheel from the
[beta 2 release assets](https://github.com/spectrochempy/spectrochempy_assistant/releases/tag/spectrochempy_assistant-v0.1.0-beta.2).
Install it from the downloaded file. The prerelease is distributed on GitHub.

## Install in the server environment

Use Python 3.11 or newer and JupyterLab 4.6.x for the initial trial (the
application uses 4.6.7). A single `py3-none-any.whl` contains the prebuilt
JavaScript and Python backend for all platforms; users do not need Node.
Scientific dependencies can have platform-specific wheels.

Choose a dedicated environment in JupyterLab Desktop's Python environment
selector. Run these commands with **that environment's Python**, which must
also run the JupyterLab server. Installing only in another notebook kernel
does not install the panel into the server.

```sh
python -m pip install --only-binary=:all: /path/to/spectrochempy_assistant_lab-VERSION-py3-none-any.whl
python -m ipykernel install --sys-prefix --name spectrochempy --display-name SpectroChemPy
```

The second command registers this environment as the kernel used by new study
notebooks. Check existing kernels with `jupyter kernelspec list` first; choose a
dedicated environment to avoid replacing another `spectrochempy` kernelspec.

Keep `--only-binary=:all:` when installing or updating the extension and its AI
extra: it lets the resolver select compatible prebuilt dependencies, including
on Mac Intel or under Rosetta, without requiring a compiler. This is a package
manager option, not something a wheel can enforce by itself.

Do not install this wheel alongside `scpy-installer-jupyter-bridge` in the same
environment: both distributions provide the same backend and frontend. Use a
separate environment from workspaces managed by the Assistant application.
Installing the main `spectrochempy-assistant` package alone still installs the
configurator, not this independently registered extension.

## Prepare and open a project

Run the following command using the same environment. The parent directory must
exist; the project folder must be new. The command displays what it will create
and asks you to type `Save`, or press Enter to cancel. `--yes` explicitly accepts
creation for scripted setup.

```sh
spectrochempy-assistant-project init /path/to/new-project
```

It creates:

```text
new-project/
  .spectrochempy-assistant-project.json
  config/
  workspace/
    AGENTS.md
    skills/spectrochempy-notebooks/
    studies/
```

It does not install software, connect an account, execute a notebook or copy
measurements. Existing folders are refused. If preparation fails, the partial
folder is retained for inspection and is not accepted without its ready marker.
Do not manually mark a partial project ready.

Start a **new JupyterLab Desktop session**, select the environment used above,
and open **`new-project/workspace`** with Open Folder. Opening the parent folder
or an individual study notebook as a new Desktop project changes the server
root and is not supported. Use the Assistant panel to open and switch studies.
For browser JupyterLab, change into `new-project/workspace` and run `jupyter lab`.
Open the SpectroChemPy Assistant sidebar and choose **New study** to create the
first notebook and its notes. The New study and Refresh buttons are directly
visible in standard JupyterLab and JupyterLab Desktop, which have no Assistant
application Home screen.

The panel supports studies, notes, external data references, the bundled guides
and their study-specific adaptations. Guidance is not proof of scientific
validation. No AI account is needed for this base path.

If the panel is absent, check `jupyter labextension list` and
`jupyter server extension list` using the server environment, then create a new
Desktop session. A kernel restart alone cannot load a newly installed frontend.

## Optional AI and study context

Install the AI dependencies in the same server environment:

```sh
python -m pip install --only-binary=:all: '/path/to/spectrochempy_assistant_lab-VERSION-py3-none-any.whl[ai]'
```

To enable the existing study-context router and MCP tool, add this hook to the
`jupyter_server_config.py` actually loaded by that server, preserving its other
settings:

```python
c = get_config()
from scpy_installer_save_bridge.mcp_connection import configure_mcp
configure_mcp(c)
c.MCPExtensionApp.mcp_port = 0
```

JupyterLab Desktop uses its own configuration directory. Find the active
directory in Desktop's server settings; do not assume it loads the application's
private `config/jupyter` folder. This hook configures the PersonaManager used by
that server, so a dedicated environment/configuration is recommended. If another
custom PersonaManager is already configured, the hook preserves it; automatic
study-context attachment then needs separate integration and is not guaranteed.
Keep the server local and authenticated as configured by Desktop.

Create a new session, use Configure AI in the panel, and explicitly choose and
authenticate a Jupyternaut provider. Installed packages are not authenticated
accounts. Opening chat does not submit a request. The project's `config/` stores
the Assistant's remembered persona choice; provider credentials remain managed
by the provider's own tools.

External agents in the integrated study chat additionally require their ACP
adapter, provider authentication and executable paths visible to the server.
The independent installer does not install or detect private connectors managed
by the application. Configure these using Jupyter AI's supported personas; test
command discovery from Desktop, whose PATH can differ from a terminal.
Connecting an external Codex/Claude client directly to MCP remains a separate
integration, not a feature delivered by this packaging change.

## Build and validation scope

From a source checkout, build the wheel with:

```sh
python scripts/build_extension.py --output dist/extension
```

This reuses the tracked prebuilt frontend. Rebuild that frontend first if its
sources change. The independent package is distinct from the existing managed
bridge, and does not change application update/rollback behavior.

Before distribution, qualify installation and the visible panel in actual
JupyterLab Desktop on each target OS, then study creation/reopening, external
data, guide editing, notebook/kernel selection, chat and MCP context. Automated
backend/packaging checks alone do not qualify Electron integration, authenticated
agents or scientific correctness.
