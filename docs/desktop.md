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
- Scientific channels are independent per component. Check versions is explicit;
  Save and apply selected affects only checked components. Installed plugins
  can also be updated or removed. Other PyPI plugins, local wheels
  and project folders use the existing plugin installer.
- Preferences use Save/Cancel and revision checks. Reading or cancelling never
  saves defaults, a failed save keeps the user's input visible, and no preference
  edit restarts an existing kernel. External MCP setup takes place in the
  agent you use. Desktop does not collect provider credentials.
- Workspace creation has its own new/empty-folder picker, scientific source options
  and progress display. Software removal confirms the affected workspace and
  safely stops Lab first; study documents and data remain in workspace/.
- Workspace maintenance uses the integrated settings panels. The former
  separate configurator and its native-window handshake have been retired.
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
study paths. Existing conversation files and recovery records from earlier
versions remain in the workspace. Use the same profile when relaunching.
Quit checkpoints before closing. A cancelled or failed checkpoint keeps the
application open. Kernels start afresh after a server stop.

Opening a study does not execute its notebook or send an AI message. The desktop
renderer has a small typed preload API; workspace paths come from a native
directory picker and study names are revalidated by the Python backend.

## Qualification still required

This slice is not the completed acceptance in [the roadmap](roadmap.md).
Independently qualify crash/power-loss recovery, dirty documents and historical drafts
across multiple browser pages, actual package replacement/rollback,
password-authenticated servers, missing environments and stale runtime records.
The upstream Lab view expects the JupyterLab application to be exposed in the
browser. When starting a stopped workspace, Desktop upgrades the exact known
pre-Desktop bundled launcher and retains `start.py.before-desktop`. Customized,
linked or different historical launchers are left unchanged and require manual
compatibility review. A running ordinary browser server is not restarted: save
and close it, then reopen the study in Desktop. Home displays the compatibility
error directly.

Before opening a study, Desktop checks a retained draft-recovery reference.
Completed receipts contain no draft bodies and are retired from Desktop state.
For a genuinely missing receipt (including references left by older versions),
Continue/Cancel explains that the old draft cannot be recovered; cancelling
preserves the reference, while continuing archives only that reference for
diagnosis. Saved chats and notebooks are kept. Unreadable records remain blocked.
The server retains empty completion metadata so repeated acknowledgements and
reopening after an external Lab shutdown do not look like missing draft data.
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

When an existing workspace used the former integrated chat profile, its next
Assistant-managed server launch disables those chat extensions for that process.
Installed packages, provider configuration, conversations and draft files stay
in the workspace. Desktop keeps existing draft receipt references under
`archivedRecoveries` in its workspace profile. Save your work and close a
server from an earlier version before reopening the study in Desktop. To update
a workspace that you usually open with its existing operating-system shortcut,
open it once from the updated Desktop Home or with
`spectrochempy-assistant --launch WORKSPACE`. This replaces the original generated
launcher with a backed-up migration, which the shortcut then uses.

## Local validation

The initial Linux trial used Electron 42.5.0, private Python 3.13,
SpectroChemPy 1.4.0, JupyterLab 4.6.7 and Jupyter AI 3.2.0 at 1120×820.
It exercised the real home page, embedded notebook and Assistant extension,
Home/resume with retained edits, cancellation, protocol-7 saving/detachment and
guarded stop, and reconnection of the same view to a restarted server. No
connector was installed or model request submitted. The automated Electron
trial disables Chromium's sandbox. Default-sandbox startup was observed in an
agent execution context, but subsequently failed in an ordinary Ubuntu terminal
with the SUID helper error above. Sandboxed launch from the user's session is
therefore not qualified. This does not qualify distribution security or other
operating systems.

A subsequent Linux trial used three complete application processes, two studies
with distinct unsent drafts and an existing offline-seeded native chat message.
It checked the original chat identities, both draft texts and unchanged message
IDs/bodies, including a draft in a study left unopened through another quit.
It also exercised the manager's guarded restart path with no package replacement.
A historical native-window trial, before retirement of the Tk interface, opened
the former configurator from Desktop,
checked the selected workspace and software/preferences/recovery entry points,
then checked version refresh on normal close. No provider message was submitted.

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
and checks a guarded maintenance restart without package replacement. It checks
that archived conversations and provider settings retain their original bytes.
It uses the same developer environment variables as the other trials.

`desktop/recovery-smoke.cjs` uses a disposable Receipt trial study and fresh
profile. It checks Cancel/Continue for a missing legacy receipt, preserves a
notebook edit across Quit and relaunch, and reopens the study after JupyterLab
shuts down independently. Neither trial executes notebook cells.

## Integrated settings trial

The local Linux settings trial opens all five panels and checks the layout at
1120×820 and 720×600. It runs the existing pinned-version check without registry
access, cancels software/connector changes before mutation, saves and reloads a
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
