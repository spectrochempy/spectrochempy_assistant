# SpectroChemPy Assistant user guide

SpectroChemPy Assistant prepares a scientific workspace and helps you organize
studies in JupyterLab. The application manages software and configuration;
the JupyterLab extension keeps the current study, data, guides and conversation
together. This is an experimental interface under active development.

## Start in Assistant Home

Choose an existing installed workspace or create a new one. A workspace contains
its own Python environment, SpectroChemPy and JupyterLab. Scientific plugins and
AI are optional. Creating or opening a study does not require an AI account.

**Workspaces…** offers **New workspace…**, **Open existing workspace…** and
**Create from current configuration…**. Creation remains available when a
workspace is selected; you do not have to stop it first. The configuration
preview lists software channels, plugins, AI connectors and supported preferences
before you choose a separate new/empty destination and install. Channels are
resolved again; this reinstalls software rather than copying the environment.

The new workspace reuses the data-folder reference and CSV preference, known
model/provider settings and the preferred persona. Original measurements,
studies, notebooks, chats, kernel/server state, API keys and account files are
not copied. Existing account access may be shared by an agent's own global
configuration; otherwise reconnect it. Missing local plugin sources or an
unrecognized source block configuration reuse with a diagnostic. You can still
create with defaults. Refresh the preview if the source settings have changed.

**Stop JupyterLab…** stops the selected workspace's server using the save choice;
it does not deselect or remove the workspace. An already stopped server is
reported explicitly, and the final action message remains visible after refresh.

Use **Settings** to manage software, scientific preferences, AI connectors and
software recovery. **Home** in the JupyterLab panel returns directly to this
welcome screen in Assistant Desktop; open notebooks and chats remain available.
In a browser-only JupyterLab session there is no Desktop Home button.

The **Help & resources** card on Home provides **Assistant user guide** for this
application and **SpectroChemPy docs** for scientific methods. The user guide is
included with the application and remains available before choosing an installed
workspace, including without a network connection.
**What's new** is also included offline, starting with the concise feature
overview for 0.1.0-beta.1. The application and Lab Help menus offer the same page.

On first launch the application uses about 80% of your screen's available work
area, with minimum usable dimensions. It remembers your resized window on normal
close and fits it back on screen if your display setup changes. Home groups Start
and Recent studies on the left, and Help and workspace controls on the right.
Long lists scroll while operation status and details remain accessible below.

## Create or open a study

From Home, choose **New study** or open an existing study. Give it a title and
choose the language of its notebook and notes. You can choose an existing data
folder instead of copying measurements into the workspace.

A study keeps a notebook, separate study notes, data references and results.
New notebooks start with a title and a SpectroChemPy import. They do not run a
scientific treatment automatically. The application opens the notebook in Lab.

In the left Assistant panel, **Current study** selects the study and reveals its
notebook. **Study notes** opens its context, decisions and construction history.
If another study has modified documents, choose **Save and switch**, **Keep tabs
open**, or **Cancel** when prompted. A failed save keeps the document open.

In browser-only Lab, open the command palette with **View → Activate Command
Palette** and search for **New SpectroChemPy study**. Other occasional study
commands are also available there.

## Select data

**Browse data…** opens the study's folder in the native file browser. Select a
file or an acquisition folder there to include it as context for the next managed
chat request. The panel shows the selected name; hover over it for the full path.
Selecting data does not load it, append notebook cells, or run a computation.

Original measurements can remain outside the workspace. A data link is access
to the originals, not a copy or read-only protection. Keep original measurements
and work on processing copies. If a folder is unavailable, check its disk,
network location or link before asking for analysis.

**Settings → Preferences** changes the default data folder and CSV separator for
new kernels. Existing studies retain their paths and running kernels retain
their current preferences.

## Use guides

Expand **Guides & examples** to see the study's active guides and enabled steps.
Choose **Change guide…** to open the catalogue and its workspace prerequisite
checks. **Use as context** activates a guide for subsequent managed chat requests.
**Open guide** reads the reference; **Adapt in study** creates or reopens an
editable study copy. Catalogue updates do not overwrite that adaptation.

In this dialog, **Active context & steps** lets you edit, reorder, disable or
remove treatment steps. **Change…** selects a dataset already loaded in the
notebook kernel when you need an explicit override. Normally matching datasets
are identified automatically when context is collected.

Guide choices, edited steps and the selected source are saved with the study.
A guide being available, or its sources having been checked, is not scientific
validation. Review the method and results for your experiment.

## Configure AI

Without AI configuration, the panel footer offers **Configure AI…**. In Desktop
this opens **Home → Settings → AI connectors**. In browser-only Lab it opens the
native Jupyternaut settings when the optional interface is installed.

You have two independent options:

- **Jupyternaut:** install the optional AI interface from the AI settings, then
  choose **Configure Jupyternaut…**. Set up your provider, models and any required
  credentials in its native settings. An external agent connector is not required.
- **External agent:** install a supported connector and sign in through its own
  account flow. Then choose its persona and model in the native study chat.

An installed connector is not proof of account access. Check the selected agent
and model before sending. The interface remembers an explicit persona selection;
provider credentials and subscriptions remain managed by that provider. Opening
settings or a chat sends no model request.

If you need to open a first chat to choose a built-in Jupyternaut model, use the
command palette action **Set up study chat**. The language of your messages and
notebook explanations can be French, English or another language supported by
the selected model; the application interface is English.

## Work with the study chat

The footer's **Study chat** menu groups **Open study chat**, **Hide side panel**
and **Configure AI…**. The native chat opens on the right, with the notebook in
the middle. Hiding it keeps its conversation and unsent draft.

Each study has its own saved conversation. Managed requests receive the study,
active guides and selected data context without filling the input with a long
pasted prompt. Opening a conversation does not submit a message or execute cells.

Use the notebook for the method, figures and reproducible code. Keep detailed
context and construction decisions in study notes. Do not copy credentials into
notebooks, notes or shared feedback.

## Update and restart safely

Open **Updates** from Home or Settings to review application and workspace
updates separately. Checks run at startup and periodically (about every six
hours while Assistant is open) when enabled. An **Updates available** button
signals available versions; network failures stay visible on the Updates page
rather than claiming everything is up to date. No check downloads or installs
software. Disable checks or change Assistant prerelease inclusion with **Save
notification preferences**. Checks contact GitHub for Assistant releases and
PyPI or official GitHub repositories for the selected scientific channels.

For **Assistant application**, choose **Download update**, then **Open installer
and quit…** when ready. The download must match the release's SHA-256 checksum
and this machine's OS/architecture. Draft releases, older releases and incompatible
assets cannot be installed by this flow. The application asks before quitting;
running workspaces use the existing save/manual/cancel and safe-stop protocol.
The system installer then asks you to complete installation (Linux package
manager, Windows installer or macOS disk image). Workspace environments and
research files are not replaced with the application. This is a full installer
handoff, not an unattended or incremental updater. The installers remain unsigned.

During private trials, release checks and downloads can use an existing GitHub
CLI sign-in with access to the repository. Assistant neither installs GitHub CLI
nor stores or displays a GitHub token. If access or connectivity is missing,
the application section explains the failure; workspace checks can still succeed.
Draft prereleases do not generate notifications until published in the repository.

For **Workspace software**, check and select the available components, then use
**Install selected workspace updates…**. Each component keeps its Stable, RC or
Latest policy and the existing transactional update and restore-point behavior.
Pinned versions, source switches and downgrades remain explicit choices under
Software; they are not advertised as newer updates. Other installed plugins
and AI connectors retain individual **Update…** controls under Software and
AI connectors. The separate automatic Latest startup option in Software retains
its behavior; disabling notifications does not disable that existing option.

Software changes that need a restart offer **Save and continue**, **I have saved - continue**, or **Cancel**. Busy computations or replies can block restarting.
Cancellation leaves the change unapplied. Keep the explicit choice rather than
closing browser tabs or killing processes to get around a blocked restart.

Software restore points apply to the environment and configuration. Study
notebooks, results and original data are kept outside software rollback. Read
the affected workspace and the confirmation before uninstalling software.

## Find help

Use **Help → SpectroChemPy Assistant user guide** to reopen this page in Lab or
the application, including when you are offline. Use the other Help entries for
scientific documentation and examples:

- [SpectroChemPy documentation](https://www.spectrochempy.fr/)
- [SpectroChemPy gallery](https://www.spectrochempy.fr/latest/gettingstarted/examples/index.html)
- [NMR documentation](https://nmr.spectrochempy.fr/)

Scientific readers, processing methods and parameters belong to the scientific
package documentation. This guide describes the application and extension.

If the chat has no model or tools, check the selected persona, provider setup
and the installed optional AI interface. If the panel reports a context save
failure or a newer edit in another window, resolve it before replacing that
context. No guide or model response alone proves that a notebook was executed.

## File browser height and JupyterLab layout

In the compact sidebar, the files section stays open and the secondary
sessions, tabs and layout sections start collapsed. Expand them only when
needed; their native headers and split handles remain usable. Your own
expansions are kept during the session rather than reset each time you browse.

**JupyterLab layout** (for example **default**) refers to the saved arrangement
of tabs and panels. It is separate from the Assistant workspace containing
Python, scientific packages and studies. Selecting or renaming a Lab layout
does not create another scientific environment or copy your measurements.

## Further references

After the SpectroChemPy links, Help groups the online references under
**Complementary libraries**: the official Python, NumPy, SciPy and Matplotlib
documentation. Under **Getting started**, you can open a Markdown tutorial or
[Python Programming and Numerical Methods](https://pythonnumericalmethods.studentorg.berkeley.edu/notebooks/Index.html),
a notebook-based introduction for engineers and scientists. These references
open in a reusable JupyterLab tab, with **Open in browser** as an explicit option.
Matplotlib currently prevents embedding. Its Lab tab explains how to open it
through the application window's Help menu (inside Assistant Desktop) or in your
browser. No external browser opens automatically. Your Assistant
workspace already provides Python and JupyterLab; skip the tutorial's
installation chapters when using that environment.

Long Assistant operations show a progress cursor and an activity indicator
with a status message. Wait for completion or follow the available cancellation
controls; the cursor returns to normal after completion, cancellation or failure.
