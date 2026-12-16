# Install the JupyterLab extension independently

This experimental path uses standard JupyterLab or JupyterLab Desktop. The
SpectroChemPy Assistant application is not required. You manage the Python
environment and its updates yourself. The application remains an alternative
with guided environment setup and software management.

Download the experimental extension wheel from the
[alpha 4 release assets](https://github.com/spectrochempy/spectrochempy_assistant/releases/tag/spectrochempy_assistant-v0.2.0-alpha.4).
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

For alpha 4, we recommend SpectroChemPy 1.5.0rc3. Run the following commands
from the folder containing the downloaded wheel. The exact version selects
the release candidate without enabling prereleases for all dependencies.

```sh
python -m pip install --only-binary=:all: "spectrochempy==1.5.0rc3" ./spectrochempy_assistant_lab-0.2.0a4-py3-none-any.whl
python -m ipykernel install --sys-prefix --name spectrochempy --display-name SpectroChemPy
```

The second command registers this environment as the kernel used by new study
notebooks. Check existing kernels with `jupyter kernelspec list` first; choose a
dedicated environment to avoid replacing another `spectrochempy` kernelspec.

For NMR notebooks, also install the optional plugin in the same environment.

```sh
python -m pip install --only-binary=:all: "spectrochempy==1.5.0rc3" "spectrochempy-nmr==0.8.0rc4"
```

Keep `--only-binary=:all:` when installing or updating the extension. It lets
the resolver select compatible prebuilt dependencies on Mac Intel and under
Rosetta without requiring a compiler. This is a package manager option.

Do not install this wheel alongside `scpy-installer-jupyter-bridge` in the same
environment: both distributions provide the same backend and frontend. Use a
separate environment from workspaces managed by the Assistant application.
The main `spectrochempy-assistant` Python package provides workspace tools.
Install the separate extension wheel to register the panel in JupyterLab.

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
Open the SpectroChemPy Assistant sidebar and choose **+ New study…** below
**Current study**. Select **Blank notebook** or **Gallery example** under
**Start from**. **Refresh list** picks up studies created elsewhere without
opening a notebook. **Delete study…** requires the study name to confirm.
Use **Workflow → Reset workflow…** to clear the workflow while keeping the study.

The panel supports studies, notes, external data references, the bundled guides
and their study-specific adaptations. Guidance is not proof of scientific
validation. No AI account is needed for this base path.

If the panel is absent, check `jupyter labextension list` and
`jupyter server extension list` using the server environment, then create a new
Desktop session. A kernel restart alone cannot load a newly installed frontend.

## Study context and local MCP

You can work without an agent, or use **Active context → Copy context for an agent** to share the saved
source and guide choices manually. For MCP, install the optional dependencies
in the environment running JupyterLab:

```sh
python -m pip install '/path/to/spectrochempy_assistant_lab-0.2.0a4-py3-none-any.whl[mcp]'
spectrochempy-assistant-project mcp enable /path/to/project
```

Connect a stdio client using the installed command's absolute path. In Codex,
place this entry in its MCP configuration:

```toml
[mcp_servers.spectrochempy_assistant]
command = "/path/to/environment/bin/spectrochempy-assistant-project"
args = ["mcp", "serve", "/path/to/project"]
tool_timeout_sec = 120
```

For saved studies only, add `"--saved-only"` to the end of the command
arguments. That mode reads the project and previews proposals without a
JupyterLab server or a graphical editor. The same project grant controls
both modes. Call `get_agent_capabilities` to see which operations are available
and whether a notebook for a specific study handle is shared.

For live notebooks, open the project's `workspace` directory in local
JupyterLab. The agent can
list studies, select one by ID, inspect the saved context and notes, or preview
a revised workflow. `propose_study_note` returns a dated, attributed Markdown
preview against the saved notes revision. The researcher can review and add
it to the notes. To expose the live notebook, select it in JupyterLab and
run **Share this study notebook with the local agent** from the command palette.
The agent continues to target that document when you change tabs. Use **Stop
sharing this notebook with the local agent** to detach the document. Closing
the document or reloading the browser also ends sharing.

Reading is the default. To grant editing and saving, enable again with
`--edit`. To allow Python execution with the notebook kernel's permissions,
enable with `--execute`. Both flags can be combined. Enabling again rotates
the grant. Restart the MCP client and share the notebook again after changing
permissions. Delete requests still require confirmation in JupyterLab.

```sh
spectrochempy-assistant-project mcp revoke /path/to/project
```

Revocation blocks subsequent calls. It cannot undo completed operations or
stop a computation already accepted by the kernel. A restarted server
requires opening the study again to obtain a new handle. One local Jupyter
server per project is supported. Use one browser view per shared notebook.
If two views share the same target, live calls refuse to select one. The relay
supports loopback JupyterLab only. Remote sessions and forwarded access are
outside this workflow. The focus is returned when the installed panel can
save it.

Upgrading the extension preserves existing notebooks, data links, study notes
and configuration files.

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
data, guide editing, notebook/kernel selection and study context. Automated
backend/packaging checks alone do not qualify Electron integration, authenticated
agents or scientific correctness.
