# Manage, restart and recover

Choose **Manage an existing workspace** and select the installed folder itself,
not the folder containing the installer. The summary shows versions, installed
plugins/connectors and JupyterLab status. Component management allows individual
updates and removals. Official plugins and external wheels/local projects can
be installed; only install code you trust.

## Restart without silently saving

Configuration changes may require restarting JupyterLab. The dialog offers:

- **Save and continue**: ask connected browser sessions to save and wait for
  confirmation. A busy kernel, save conflict, missing browser or failed save
  prevents the restart. Dirty raw-data documents are not saved automatically.
- **I have saved - continue**: you take responsibility for saving; the
  configurator continues without asking the browser to save.
- **Cancel**: leave the configuration and server unchanged.

The choice is made for each operation. JupyterLab's ordinary periodic autosave
is independent. Before upgrading the configurator's bundled panel on an older
workspace, save your work, use JupyterLab **File > Shut Down**, then reopen via
**Open SpectroChemPy Assistant**. Closing a browser tab alone does not stop the server.

## Return to an earlier software state

Managed plugin/connector updates create a local restore point first. Use the
restore-point management dialog to choose an earlier state and confirm the
installed workspace. Snapshots contain private software, launchers and managed
configuration. They exclude study notebooks, data, account credentials and user
settings. Restoring software therefore does not undo an analysis or restore
lost data. Snapshots consume disk space, remain on the same machine and are not
portable installations. An interruption during file replacement can require
manual recovery. Keep independent research backups.

## Uninstall

Close JupyterLab and its kernels, select the exact installed workspace, and use
**Uninstall...**. The configurator removes managed software and keeps workspace/
and extra personal files. An external data folder is not removed. You can create
another workspace to test a different scientific version without modifying the
current one. Selecting another core version is currently a new-workspace flow,
not an in-place core upgrade.

## Troubleshooting

- **JupyterLab seems slow to open**: watch the starting message and progress log;
  avoid repeatedly clicking launch. Inspect the workspace logs/ folder if it fails.
- **Panel absent or stale**: stop the server with File > Shut Down and reopen it
  through the current configurator. Check you opened the intended workspace.
- **Wrong scientific version**: check sys.executable in the notebook and select
  the workspace's SpectroChemPy kernel.
- **Save and continue blocked**: reopen the browser, finish/cancel running cells,
  resolve file conflicts, save explicitly, then retry or cancel.
- **External data missing**: check mount permissions and config.local.json;
  the installer does not copy external measurements.
- **AI executable works but chat fails**: inspect provider authentication and
  agent configuration separately; a local version check is not a model test.

Logs and diagnostic files may reveal machine paths; inspect them before sharing.
Do not share server access tokens or account credentials.
