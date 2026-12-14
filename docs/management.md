# Manage, restart and recover

From Desktop Home, choose **Workspaces… → Open existing workspace…** and
select the installed workspace folder. Open **Settings → Software** to
review installed versions and manage scientific packages. Only install
plugins, wheels and local projects you trust.

To use the running server in another browser, open **Settings → Workspace →
Advanced maintenance** and choose **Copy browser connection…**. The private
link may include an access token. Keep it confidential. If the server requires
a password, enter it in the browser. Shut down password-only servers manually
before changing their configuration.

## SpectroChemPy preferences

Open **Settings → Preferences** to change the default data folder or CSV
separator (comma, semicolon or space). Choose an existing readable folder.
Select **Save preferences** to keep your changes or **Cancel edits** to discard
edits. Opening the page does not save anything. A failed validation keeps the
window and edits available for correction. If another process changed the
preferences meanwhile, cancel and reopen the page before trying again.

These are defaults for this workspace, saved in its private SpectroChemPy
configuration. New kernels read them; running kernels keep their existing
values. Saving does not restart JupyterLab or execute notebook cells. Existing
studies retain their data paths, and no data are moved. The data folder is the
initial suggestion when choosing data for a new study in a newly opened
JupyterLab session. Scripts can still supply
their own paths or CSV separator explicitly. Personal preferences outside this
workspace are not modified.

## Restart without silently saving

Configuration changes may require restarting JupyterLab. The dialog offers:

- **Save and continue**: ask connected browser sessions to save and wait for
  confirmation. A busy kernel, save conflict, missing browser or failed save
  prevents the restart. Dirty raw-data documents are not saved automatically.
- **I have saved - continue** checks that open documents are clean. Save your
  edits yourself before choosing this option.
- **Cancel**: leave the configuration and server unchanged.

The choice is made for each operation. JupyterLab's ordinary periodic autosave
is independent. Browser tabs can stay open: they briefly display a restart page,
then return to their JupyterLab workspaces. Desktop waits until every
connected Lab page has unloaded its old collaborative documents before stopping
the server. Kernels restart, so their Python variables are lost. JupyterLab
does not rerun notebook cells automatically.
The final stop request validates the committed browser state on the server and
closes its listener atomically. A browser arriving after commitment cancels that
ticket; a cancelled multi-server stop reopens servers already stopped.

Keep runtime and recovery files private. When upgrading an older workspace
that cannot restart automatically, save your work, choose **File → Shut Down**
in JupyterLab, close its browser tabs and reopen the workspace from Desktop.
Closing a browser tab alone does not stop the server.

## Return to an earlier software state

Managed plugin updates create a local restore point first. In **Settings →
Recovery**, select a restore point and confirm the workspace. Snapshots
contain private software, launchers and managed
configuration. They exclude study notebooks, data, account credentials and user
settings. Restoring software therefore does not undo an analysis or restore
lost data. Snapshots consume disk space, remain on the same machine and are not
portable installations. An interruption during file replacement can require
manual recovery. Keep independent research backups.

## Uninstall

Close JupyterLab and its kernels. Check the selected workspace, then open
**Settings → Workspace → Advanced maintenance** and choose **Remove workspace
software…**. Desktop keeps the `workspace/` directory, personal files and
external data. To change scientific versions, use **Settings → Software**.

## Troubleshooting

- **JupyterLab seems slow to open**: watch the starting message and progress log;
  avoid repeatedly clicking launch. Inspect the workspace logs/ folder if it fails.
- **Panel absent or stale**: stop the server with File > Shut Down and reopen it
  from Desktop Home. Check you opened the intended workspace.
- **Wrong scientific version**: check sys.executable in the notebook and select
  the workspace's SpectroChemPy kernel.
- **Save and continue blocked**: reopen the browser, finish/cancel running cells,
  resolve file conflicts, save explicitly, then retry
  or cancel. An older cached Assistant extension requires reloading every Lab tab.
- **External data missing**: check mount permissions and config.local.json;
  the installer does not copy external measurements.
- **External client cannot connect**: check the MCP configuration in that client
  and whether Desktop has enabled its local connection.

Logs and diagnostic files may reveal machine paths; inspect them before sharing.
Do not share server access tokens or account credentials.


## Scientific versions and channels

Open **Settings → Software** to check installed versions, channels and Git
revisions. **Check versions** displays available updates. A failed check
means the available version is unknown.

Select the components to change and choose their channels independently:

| Channel | Source | Installation in Desktop |
| --- | --- | --- |
| Stable | Newest non-yanked final release on PyPI | Manual |
| RC | Newest non-yanked published release candidate, excluding alpha/beta/dev | Manual |
| Latest (master) | Exact current commit of the official master branch | Review available updates and select Install |
| Pinned | An exact published version entered by the user | Manual |

RC reports an error if no candidate is published; it does not silently substitute
a stable release. Latest refers to Git master, not the newest PyPI release. NMR
uses its own official repository; other bundled official plugins use their
subdirectories in the SpectroChemPy repository. The commit and built-wheel digest
are recorded even if the package's version number stays unchanged.

**Check versions** preserves your pending selections. **Save and apply selected** changes
only selected components. You can update SpectroChemPy and plugins together.
A plugin-only update constrains the installed core and other plugins; an
incompatible request stops during dependency checking instead of upgrading the
core implicitly. Necessary shared dependencies can change when compatible;
JupyterLab and the protected notebook packages remain constrained.

Desktop checks for updates in the background. It waits for your selection
under **Updates** before installing packages, even when JupyterLab is closed.
If general notifications are off, the existing Latest preference enables a
separate startup check for tracked Latest components when the server is stopped.
Change it under **Software** without changing installed packages or channels.
A legacy core installation sourced from the official master branch is recognized
as Latest tracking. Running sessions retain the **Save and continue / I have saved
- continue / Cancel** choice before a restart.

Before replacing packages, the updater saves a verified software restore point.
It checks dependencies and plugin loading after installation and restores the
previous software if those checks fail. Restore points consume disk space and
remain available through **Restore previous software…**. Studies, notebooks,
guide context, scientific data and account settings are outside this replacement.
This verifies package compatibility/loading, not scientific validity of an analysis.
