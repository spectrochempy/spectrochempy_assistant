# Client adapters

Read the section for the current client. These are implementation starting
points, not a requirement to change all clients together.

## Shared behavior and scientific ownership

Reuse study_files.py, study metadata, study notes, environment provenance and the
bundled guide catalogue. Keep original data and adapted guides intact. Scientific
processing remains in SpectroChemPy/plugins, using their public APIs; a host UI
should not introduce a second implementation of an analysis.

Express actions such as create/open study, view/adapt guide and choose AI in
client-independent terms. Host adapters handle opening documents, selecting the
kernel, clipboard and lifecycle. Shared terminology and file formats matter more
than identical button positions.

## Native configurator (implemented)

Sources: src/scpy_installer/app.py, branding.py and the focused *_dialog.py
modules. Use the existing Tk/ttk structure and font configuration. The form can
scroll; progress and actions must remain usable. The current layout is exercised
at 900×760 and 720×600, but OS scaling and font metrics also matter.

After resizing, let the native event loop process geometry changes before
judging the layout. Watch worker completion states rather than a fixed short
sleep. A font or canvas edit should not trigger a costly resize loop.

Native launchers are separate client boundaries: cmd.exe, PowerShell and POSIX
shells have different quoting. A string inspection or execution through an
explicit shell does not prove that the production subprocess call works. Use
native regressions for the actual invocation and representative paths when
changing these boundaries. Current Windows limitations are recorded in the PR
checks and docs/validation.md.

## JupyterLab (implemented)

Sources: bridge-frontend/assistant-panel.js, assistant-panel.css, index.js;
backend assistant_service.py, guide_service.py and the save bridge. Respect the
JupyterLab document manager, rendering and command APIs. Keep untrusted guide
Markdown untrusted. File-changing server requests retain authentication and
workspace/study path validation.

Fit the narrow sidebar rather than copying the desktop configurator into it.
Selecting a study opens or reveals its notebook; changing the active study
document updates the selector without reopening another document. Keep other
tabs and unsaved edits intact. Resolve notebook and notes names from study.json
(new studies use their slug; legacy analysis.ipynb and STUDY.md remain valid).
Make the target of an adapt/open/copy action clear. Open reference guides read-only; edit the study
copy. Copying an adapted request uses saved content and explains dirty-file
blocking. Clipboard failure needs a usable fallback.

Keep the study/guide panel distinct from the existing AI chat. When adding a
chat entry point or preferred-agent behavior, check the installed Jupyter AI/chat
API and separate persona selection from a provider's default model. Do not invent
a connection state or claim tool execution from a chat response alone.

Rebuild tracked frontend assets from the npm lockfile after source changes.
Use an isolated JupyterLab/browser session when exercising the panel. Check a
fresh server/browser if the change affects extension loading; closing a tab does
not stop JupyterLab.

## VS Code (planned)

No VS Code Assistant extension is implemented yet. Start by validating an
existing study, its notebook and the same scientific Python/kernel with the
Python/Jupyter extensions. Notebook kernel selection is distinct from selecting
a Python interpreter for ordinary scripts. Do not convert a study or copy data
just to open it in another editor.

For a dedicated integration, consider native commands and views before a webview.
Reuse shared study/guide behavior behind a client adapter; the JupyterLab plugin
cannot be installed unchanged in VS Code. Use VS Code document/workspace/kernel
APIs for host actions. If a webview is needed, constrain its messages and resource
access, and keep credentials and server tokens out of displayed content.

Validate dirty editors, reopening a study, a changed active notebook and missing
kernel/backend cases in VS Code itself. Reuse shared intent and terminology, but
follow VS Code's focus, keyboard, theme and panel conventions. A JupyterLab test
cannot substitute for this client validation.
