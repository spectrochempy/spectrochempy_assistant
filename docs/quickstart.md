# Install and open your workspace

## Start the configurator

For this local source delivery, use a Python with Tk support (3.11 or newer):

```sh
python -m pip install /path/to/spectrochempy_assistant
spectrochempy-assistant
```

The command `spectrochempy-setup` opens the same program. This installs the
configurator, not the scientific environment. To isolate the configurator itself,
create a venv first; activate `.venv/bin/activate` on Linux/macOS or
`.venv\Scripts\Activate.ps1` in Windows PowerShell. Some Linux distributions
provide Tk as a separate system package. A native binary avoids this prerequisite.

A native installer built for your OS can be opened directly:

| System | Artifact | Start |
| --- | --- | --- |
| Linux | `SpectroChemPy-Assistant-linux-x86_64.run` | Enable executable permission and open, or run `chmod +x` then `./...run` |
| Windows | `SpectroChemPy-Assistant.exe` | Double-click |
| macOS | `SpectroChemPy-Assistant.app` | Open the application bundle |

Windows/macOS artifacts are not available in this local Linux delivery. Future
unsigned binaries may trigger OS protection prompts; signing and notarization
are separate release tasks. Only run binaries from a source you trust.

## Create a workspace

1. Select **Create a workspace** and a new or empty local folder, preferably
   outside cloud synchronization.
2. Select the SpectroChemPy source. **Published release** uses an exact version;
   **Development (GitHub)** downloads an official branch, tag or commit and
   records the resolved SHA; **Development sources** builds a local checkout.
   Missing Git is downloaded privately when needed, without changing system Git.
3. Click **Install** and follow the progress/log area.
4. On completion, the management screen opens. Optional **Install scientific
   plugins...** and **Install AI connectors...** each open a selection dialog.
5. Click **Open SpectroChemPy Assistant**. A starting message remains visible while
   JupyterLab starts. The browser then opens the workspace.

The default profile is Python 3.13, SpectroChemPy 1.4.0 and JupyterLab 4.6.7.
To try 1.5 development, select **Development (GitHub)** and the intended revision;
inspect the resulting version and `SOURCE.json`. Development is not equivalent
to a released 1.5. Internet and free disk space are required. The base Linux
trial used about 650 MB; AI connectors and restore points require considerably
more. There is no fully offline installation or transitive dependency lock yet.

## Use the same Python everywhere

The installed workspace owns its Python; it does not change the system Python.
The configurator starts JupyterLab and registers its **SpectroChemPy** kernel in
that environment. Select that kernel in notebooks. Check it with:

```python
import sys
import spectrochempy as scp
print(sys.executable)
print(scp.__version__)
```

For manual commands, replace `<root>` by the installed workspace folder:

| System | Scientific Python |
| --- | --- |
| Linux/macOS | `<root>/env/bin/python` |
| Windows | `<root>\env\Scripts\python.exe` |

Prefer the generated launcher or **Open SpectroChemPy Assistant** over a global `jupyter
lab` command: the launcher supplies the private configuration and bundled panel.
The configurator's own Python may differ from this scientific Python.

The application window and generated Linux menu shortcut use the SpectroChemPy
logo. Native Windows and macOS builds include the icon. Linux file managers may
still show a generic executable icon for the .run file itself; this does not
change the application or menu icon. Recreate an older pinned shortcut after
installing this version if the desktop continues to show its cached old icon.
