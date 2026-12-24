# Desktop feasibility prototype

Native preview packaging is now prepared separately; see
[Desktop preview installers](desktop-installers.md) for formats, build commands
and the distinction between local trials and three-platform qualification.

This developer prototype reuses JupyterLab Desktop's **LabView** and its
navigation/authentication handling at revision
`9107ff402a715a38eb82fc04e62a8802614b0b37`. A small SpectroChemPy entry point adds
an English home page. It does not launch upstream's generic application, Conda
manager, news feed or update service. Upstream sources and their BSD license
remain in a separate, pinned build checkout; there is no remote fork.

## Run locally

Use Python with the Assistant dependencies installed. Preparation
downloads the pinned upstream tree, installs its frozen Yarn lockfile using
Node 24.15.0 and Yarn 1.22.22, and builds its components. Node is local to the npm
execution; the machine's Node installation is not replaced.

```sh
python scripts/desktop.py prepare
python scripts/desktop.py start --workspace /path/to/installed-workspace
```

Omit `--workspace` to choose one from Home. `--upstream` selects an existing
pinned build checkout; `--profile` selects a disposable Electron profile for a
trial. Set `TMPDIR` to disk-backed scratch for preparation. The default profile
is separate from standard JupyterLab Desktop and stores workspace paths/ports,
not connection tokens. These commands run from source; the
[Desktop preview](releases/desktop-v0.1.0-alpha.1.md) supplies native installers
for users who do not need a development checkout. On macOS, the source
launcher uses Electron's development app bundle, whose native menu can be named
**Electron**. The packaged app uses the **SpectroChemPy Assistant** bundle name.

### Linux sandbox startup failure

A source checkout can abort with `setuid_sandbox_host.cc` when the downloaded
`chrome-sandbox` helper lacks root ownership/mode 4755 and the system restricts
unprivileged user namespaces. The launcher keeps sandboxing enabled by default
and never retries automatically without it or changes system permissions.

For a disposable local trial with trusted content, explicitly use:

```sh
python scripts/desktop.py start --no-sandbox
```

This disables Chromium's process sandbox, including for the embedded Lab view.
[Electron reserves this switch for testing](https://www.electronjs.org/docs/latest/tutorial/sandbox).
It is a prototype workaround, not a distribution fix. A packaged release needs
a supported sandbox setup qualified from an ordinary user session. Do not run
the application as root or disable Ubuntu's protections globally to launch it.

## Available slice

- Home shows the selected workspace, installed versions and recent studies.
- For longer operations, a progress window appears after one second. During
  installation it shows the current step. Choose **Minimize** to follow the
  operation in a banner, then select the banner to reopen the window.
  Minimizing keeps the operation running. Expand **Operation details** for
  the log. On failure, review **Copy diagnostic** output for private paths
  and other sensitive details before sharing it.
  **System**, **Light** and **Dark** apply to Home and Workspace settings.
  Workspace settings includes Software, External agents, Preferences, Recovery
  and Workspace. The existing Python services handle workspace changes.
- An empty studies list offers a preview of a synthetic FTIR spectrum. Open
  the preview with or without a workspace. **Copy to my workspace** creates an
  editable study with sample data once a workspace is ready.
- **Start from a gallery example…** opens the gallery inside Desktop.
  **Import notebook** is available on core and NMR gallery pages that publish
  a notebook. If no workspace is ready, the toolbar offers to choose or create
  one. Running an NMR example requires the plugin in the workspace.
  Choose a title to create a study from the example. Outputs are cleared and
  external example data must be supplied separately. Desktop opens the new
  notebook in JupyterLab. If opening fails, the study remains on Home.
- **Documentation**, **GitHub** and **Report an issue** open inside the Desktop
  window. Use **Back to Assistant** to return to Home or **Open in browser** to
  continue in your usual browser. These pages require an Internet connection.
- In a source build, the Dev launcher can set `SCPY_DEV_KERNEL_SPEC` to the
  private kernel.json for `SCPY_DESKTOP_WORKSPACE`. When its Python path lists
  the Core and optionally the NMR source directories, **Software** shows each
  checkout, branch, revision and local changes. Hover over a row for its path.
  Restart the kernel to load changed Python code. The channel selectors still
  control the packages installed in the workspace.
- Scientific channels are independent per component. Check versions is explicit;
  Save and apply selected affects only checked components. Installed plugins
  can also be updated or removed. Other PyPI plugins, local wheels
  and project folders use the existing plugin installer.
- Preferences use Save/Cancel and revision checks. Reading or cancelling never
  saves defaults, a failed save keeps the user's input visible, and no preference
  edit restarts an existing kernel. When the kernel supports
  `scp.preferences.traceback_mode`, **SpectroChemPy errors** offers Automatic
  (compact in notebooks), Compact (also in scripts) and Full. Run `%tb` after
  an error to inspect the full traceback once. The Dev launcher uses its own
  preferences folder for the local kernel.
- External MCP setup takes place in the
  agent you use. Desktop does not collect provider credentials.
- Workspace creation has its own new/empty-folder picker, scientific source options
  and progress display. Software removal confirms the affected workspace and
  safely stops Lab first; study documents and data remain in workspace/.
- Use **Settings** on Home to manage your workspace.
- New study defaults to the existing English scaffold. Study options also offer
  French notebook/notes, an external measurements folder, an optional data link
  and creation without opening JupyterLab immediately. Select a study to launch through
  the private Python launcher and open its metadata-defined notebook. Data links,
  notes and guides remain the extension's responsibility.
- Assistant → Home (`Alt+H`) retains the Lab view and its document/input models.
  Resume study (`Alt+S`) returns without reloading a live session, or restarts
  a workspace you explicitly stopped. After an orderly application
  quit and relaunch, Resume study reopens the last study. Each workspace has
  one retained Lab view and reuses an existing unique local server.
- Stop workspace and Quit offer Save and continue / I have saved - continue /
  Cancel. They reuse the existing protocol-7 browser checkpoint, detach and
  guarded stop. Busy notebooks or a failed handshake keep Desktop open.
  Home remains available after stopping. Reopening requests the previous port
  so the retained handover page can reconnect to the new server generation.
  A software-management restart preserves the server's Desktop launch mode.
  If JupyterLab was already shut down separately, Desktop quits without asking
  that stopped server to confirm saving. An unreachable server with a retained
  runtime record remains ambiguous and keeps quitting blocked.

The private Electron profile remembers the workspace, its previous port and
study paths. Use the same profile when relaunching.
Quit checkpoints before closing. A cancelled or failed checkpoint keeps the
application open. Kernels start afresh after a server stop.

Opening a study does not execute its notebook or send an AI message, except
for a previously approved run in Desktop's automatic opening mode for a fresh
Python session. The desktop renderer has a small typed preload API; workspace
paths come from a native directory picker and study names are revalidated by
the Python backend.

## Qualification still required

This slice is not the completed acceptance in [the roadmap](roadmap.md).
Independently qualify crash/power-loss recovery, unsaved notebook edits
across multiple browser pages, actual package replacement/rollback,
password-authenticated servers, missing environments and stale runtime records.
The upstream Lab view expects the JupyterLab application to be exposed in the
browser. When starting a stopped workspace, Desktop upgrades the exact known
pre-Desktop bundled launcher and retains `start.py.before-desktop`. Customized,
linked or different historical launchers are left unchanged and require manual
compatibility review. A running ordinary browser server is not restarted: save
and close it, then reopen the study in Desktop. Home displays the compatibility
error directly.

Desktop lists studies before loading package versions. It preloads JupyterLab
Desktop modules after Home becomes interactive. The server and notebook open on
request. The study list skips the scientific import used to prefill the data
folder when creating a study.

Startup checks only notify. Review available workspace updates under **Updates**.
The Latest setting in Software enables a separate check when general checks are
off. Installation retains the save/manual/cancel choice for running sessions.
Native Desktop packaging and installed-application Home/controller smoke now
pass on Linux x64, Windows x64 and macOS ARM64. Signing, real-user downloaded-app
security and complete embedded scientific workflows on macOS/Windows remain
separate qualification.

Use disposable studies for development trials. Source inspection and mocked
backend tests alone do not establish native notebook recovery, scientific workflow
validation or compatibility on another OS.

Save your work and close the previous JupyterLab server before reopening
the study in Desktop. To update
a workspace that you usually open with its existing operating-system shortcut,
open it once from the updated Desktop Home or with
`spectrochempy-assistant --launch WORKSPACE`. This replaces the original generated
launcher with a backed-up migration, which the shortcut then uses.

## Local validation

The initial Linux trial used Electron 42.5.0, private Python 3.13,
SpectroChemPy 1.4.0 and JupyterLab 4.6.7 at 1120×820.
It exercised the real home page, embedded notebook and Assistant extension,
Home/resume with retained edits, cancellation, protocol-7 saving/detachment and
guarded stop, and reconnection of the same view to a restarted server.
The automated Electron
trial disables Chromium's sandbox. Default-sandbox startup was observed in an
agent execution context, but subsequently failed in an ordinary Ubuntu terminal
with the SUID helper error above. Sandboxed launch from the user's session is
therefore not qualified. This does not qualify distribution security or other
operating systems.

Focused local checks:

```sh
python -m pytest tests/test_desktop_backend.py tests/test_studies.py tests/test_installer.py -q
node --test desktop/lifecycle.test.cjs
node --test desktop/session-state.test.cjs
```

`desktop/smoke.cjs` is a developer-only destructive lifecycle trial for an
explicitly disposable installed workspace containing a study named Desktop trial.
It edits that notebook and stops the fixture server. Set `SCPY_JLD_SOURCE`,
`SCPY_DESKTOP_PYTHON`, `SCPY_DESKTOP_WORKSPACE`, `SCPY_DESKTOP_PROFILE`,
`SCPY_DESKTOP_SMOKE_OUTPUT` and `PYTHONPATH=src` before invoking it with Node.
Its screenshots/results remain local; they contain machine paths. Never point
this trial at a personal study or workspace.

`desktop/restart-smoke.cjs` opens a disposable study called Desktop trial with
a fresh profile. It edits and saves the notebook on Quit, resumes it on relaunch,
and checks a guarded maintenance restart without package replacement.
It uses the same developer environment variables as the other trials.

`desktop/recovery-smoke.cjs` uses a disposable Receipt trial study and fresh
profile. It checks recovery decisions, preserves a notebook edit across
Quit and relaunch, and reopens the study after JupyterLab
shuts down independently. Neither trial executes notebook cells.

## Integrated settings trial

The local Linux settings trial opens the settings panels and checks the layout at
1120×820 and 720×600. It runs the existing pinned-version check without registry
access, cancels software changes before mutation, saves and reloads a
CSV preference through the private scientific Python, verifies Cancel writes
nothing, and preserves visible edits after an external preference revision.
Fixture configuration is restored after the trial. It does not sign in, send a
model request, replace packages or execute notebooks. Real package replacement,
rollback and additional Desktop platforms still require separate qualification.

`desktop/integration-smoke.cjs` requires an explicitly disposable installed
workspace with a regular private environment (preferences intentionally reject
linked environments). It uses the same developer environment variables as the
other trials. `desktop/shutdown-smoke.cjs` tests JupyterLab's ordinary shutdown
API followed by Desktop Quit. Neither should target a personal workspace.
