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

## Electron Desktop and command-line compatibility

Electron is the graphical application. Workspace, scientific software, plugins,
connectors, preferences and restore points use the integrated Home/settings
flows and shared Python services. The former Tk dialogs and separate manager
have been retired. Keep save/continue/cancel behavior and data preservation.

The Python commands remain stable: headless options use workspace services;
without options they open the installed Electron application. The wheel does
not bundle Electron. Preserve actionable failure for a missing Desktop and
support explicit custom executable locations without a shell command string.
Validate native command execution and paths with spaces on the real target OS;
a Linux launch test does not qualify Windows or macOS.

## Shared user help

Keep scientific documentation links and the Assistant user guide accessible in
Help in Lab and Desktop, including before a workspace is configured in Desktop.
Use `docs/usage.md` as the shared source; rebuild its standalone HTML and prebuilt
Lab assets after edits. Local help must not depend on a future RTD deployment.
Keep its direct Home entry in the existing Help & resources card. Group external
library references after SpectroChemPy links; distinguish official Python docs
from a beginner course. In Lab, documentation and tutorial menu entries open
in a reusable Lab tab, with external browsing offered as an explicit fallback. The selected beginner resource is Berkeley's Python
Programming and Numerical Methods; do not ask users to reinstall Python to use it.

Long operations show a progress cursor and a visible status message, restored
after success, cancellation and failure. Waiting for a user's dialog response is
not a busy operation. Respect reduced-motion preferences for activity indicators.

Updates separate the application from the selected scientific workspace.
Notification checks are read-only and independently report connection/access
failures; a failed check is not an up-to-date result. Installation is explicit.
Application installer handoff uses only the official matching release asset,
checks its checksum, and retains save/cancel before quitting. Do not request or
persist GitHub credentials in the renderer. Workspace updates reuse their
existing channel, confirmation and restore-point services; never advertise a
downgrade or a pinned/source switch as a newer version. Keep notification
preferences distinct from the separate Latest startup check. Neither check
installs packages. Defer the scientific data-folder lookup to the new-study
form so opening an existing study does not import the scientific stack.

## JupyterLab (implemented)

In standard JupyterLab and JupyterLab Desktop, expose New study and Refresh
directly in the panel: these clients have no Assistant application Home screen.
The specialized Assistant Desktop keeps its existing Home and secondary actions.
Without the optional Jupyternaut interface, Configure AI opens the bundled
independent-installation guide rather than referring to an unavailable Home.

Sources: bridge-frontend/assistant-panel.js, assistant-panel.css, index.js;
backend assistant_service.py, guide_service.py and the save bridge. Respect the
JupyterLab document manager, rendering and command APIs. Keep untrusted guide
Markdown untrusted. File-changing server requests retain authentication and
workspace/study path validation.

Fit the narrow sidebar rather than copying the desktop configurator into it.
Keep the validated Desktop welcome screen unchanged unless explicitly requested.
The December trial authorizes a focused Home adjustment: Start above Recent
studies on the left, Help and workspace controls on the right, with a persistent
bottom area for operation status/details. Preserve branding and existing actions.
Prefer useful available-screen sizing on first launch, restore user dimensions
on normal close, and keep the window on-screen after display changes. Verify
long study lists and the expanded operation log at small sizes.
Workspaces… groups new/default, existing and reuse-current-configuration choices.
Do not hide creation when an environment is selected. Reuse reinstalls software
with the selected channels; it does not clone env/, studies, conversations,
runtime credentials or server configuration. Show a source revision/preview and
reject changed/unreproducible inputs before installing into a separate new folder.
Copy only recognized non-secret AI settings and keep account reconnection explicit.
Stop JupyterLab is server lifecycle, not deselecting a workspace. Preserve its
completed/already-stopped/cancelled result through any queued automatic refresh.
Panel Home returns to that retained Desktop screen, without another Home tab
in Lab; omit it in browser-only Lab. Keep studies, notes and Browse data visible,
with guides and occasional actions under collapsible sections. AI settings must
expose native Jupyternaut configuration without requiring an external connector.
Retain the SpectroChemPy logo next to Study as the extension’s identity.
Match the approved panel mockup’s composition: plain data name and metadata,
compact guide summary with the catalogue/editor on demand, and the AI block at
the bottom with one Study chat menu. Do not scatter its hide/settings controls
as permanent buttons. Compare the rendered panel with the approved mockup;
passing behavioral tests is not visual acceptance. Use a fresh Lab layout when
checking initial sizing, and also preserve existing user layouts.
Give the primary file listing useful height. Secondary Files sections start
collapsed, but preserve user expansions during the session. Label the native
Workspaces section JupyterLab layout without changing its identifier or confusing
it with the installed scientific workspace.
Do not present an installed interface as an authenticated connection or fill the
panel with empty chat controls. Retain access to settings before a first study.
Selecting a study opens or reveals its notebook; changing the active study
document updates the selector without reopening another document. On a study
change, close other-study document tabs after an explicit Save and switch / Keep
tabs open / Cancel choice if edits exist. Keep general documents and references
open. A save failure keeps the edited document open; never automatically save
modified raw data, read-only files or conflicting independent views. Resolve notebook and notes names from study.json
(new studies use their slug; legacy analysis.ipynb and STUDY.md remain valid).
Make the target of an adapt/open/copy action clear. Open reference guides read-only; edit the study
copy. Copying an adapted request uses saved content and explains dirty-file
blocking. Clipboard failure needs a usable fallback.

Keep the study/guide panel distinct from the existing AI chat. When adding a
chat entry point or preferred-agent behavior, check the installed Jupyter AI/chat
API and separate persona selection from a provider's default model. Do not invent
a connection state or claim tool execution from a chat response alone.

The study chat entry point creates or reopens one native .chat document in that
study on explicit request. Preserve its identity/history and never copy ACP
session metadata to another study. Opening or copying context must not submit
a message. Resolve context document names through study metadata. Keep provider selection separate from chat storage; an installed executable
alone does not prove a ready AI connection. On startup,
replace a visible restored general-chat sidebar with the Assistant panel once.
Open each study chat as a native document in the right sidebar, keeping the
notebook in the main area and the Assistant on the left. Keep DocumentWidget title labels
as filenames: assigning title.label can rename the backing file. Use a separate
caption/header for a friendly display name. Preserve document/input
models when changing studies instead of disposing and recreating them. Keep restored study chats visible; hiding the general chat must
not hide the study conversation.
Keep a visible study chat aligned with study selection and active study documents.
A manual study-chat tab selection reveals its matching notebook. Preserve each
chat model, unsent input and ACP identity; never authorize another study or copy
sessions to compensate for a mismatched panel. Ignore stale asynchronous opens.
Remove other-study chat tabs from the shell without disposing their native
widgets or input models, retaining their drafts and identities for reopening.
Keep manual access and do not force a sidebar open when the user left it
collapsed or on a different panel.

Keep Browse data beside Study notes. The shared picker offers study data and
the default SpectroChemPy folder without changing the study link. A selected file or acquisition folder
is context for the next managed chat request, not an instruction to append cells.
Persist the guide plan and selected source in assistant-context.local.json via
scoped, authenticated backend requests. Restore it before using the study, show
save/restore errors, and protect newer edits from another window. Keep raw kernel
objects and identities ephemeral. Browser layout restoration is not a new source
selection. Verify a fresh browser and a fully restarted server, not just tab reuse.
Use automatic selection for a unique live match. Context collection remains
non-modal: send multiple matches as ambiguous context rather than blocking a
message with a dialog. Keep the dialog under Change… for explicit manual override.
The current request controls whether processing or an input clarification is
needed; a later API question must not rerun active guides or restart the kernel. Keep Copy study context under More… for external
clients. Desktop controls have descriptive hover titles and keyboard access.
New notebooks contain a title and SCP import only; agents should reuse or update
existing loading cells and prefer notebook-relative data/ paths, including links
to external originals. Keep configuration JSON out of notebook boilerplate.
Preserve dirty notebooks and outputs. New studies prefill scp.preferences.datadir
but allow another location; never reset existing data folders on refresh.
Folder lists in dialogs need an explicit usable minimum height under host CSS.

For managed configuration restarts, preserve the explicit save/manual/cancel
choice and require a compatible handshake from every connected Lab page. Wait
for both its neutral-page receipt and old socket disconnection before shutdown;
an overlay alone leaves Yjs documents alive and can duplicate chat history after
reconnection. Wait for a new server generation before returning to Lab. Preserve
unsent inputs through private, user-scoped runtime receipts, remove them after
restoration, and never serialize histories or ACP session metadata into them.
Do not silently deduplicate messages, submit drafts, or kill an active AI reply.
Test consecutive managed restarts with browser tabs left open, distinct drafts,
and message-ID/body plus model-call comparisons after all tabs have reconnected.
Validate the ticket again at the actual server stop, without yielding between
that check and closing the listener. A late browser cancels the ticket. Check
native persona processing, not just writers, for thinking/tool-wait phases.
Keep checkpoint ownership tied to retained chat/input models, not toolbar
mounting. The native general-chat picker unmounts views while keeping models.
Carry forward recovery inputs that have not yet been reopened, and check the
server's persona processing state even when no corresponding view is mounted.
Persist each restored input acknowledgement before discarding its receipt entry.
Retain empty completion metadata after all draft bodies are consumed, so a saved
Desktop reference can be distinguished from an unavailable recovery file. Clear
completed references before opening Lab. A missing legacy reference requires an
explicit Continue/Cancel explanation; retain its reference for diagnosis after
continuing, and preserve it unchanged on cancellation. Never infer that a missing
file proves an unsent draft was restored, and never bypass active-work checks.
Retire a superseded receipt only after the new durable receipt reaches recovery;
page reload and consecutive handovers must preserve unopened inputs without
resurrecting consumed drafts.

Rebuild tracked frontend assets from the npm lockfile after source changes.
Use an isolated JupyterLab/browser session when exercising the panel. Check a
fresh server/browser if the change affects extension loading; closing a tab does
not stop JupyterLab.

## Specialized JupyterLab Desktop (feasibility direction)

See docs/roadmap.md for the audited upstream revision and bounded prototype.
The welcome surface and desktop lifecycle are new adapters; keep the existing
JupyterLab study/guide/chat behavior and Python workspace manager authoritative.
The controller must work while the scientific environment is stopped or updated.
Investigate an externally owned loopback server connection, with one server per
managed workspace. Do not inherit upstream local-server termination as a
substitute for our save/detach/guarded-stop protocol. Returning home is navigation;
stopping a workspace remains an explicit managed operation.

Use multi-document Lab so notebook, notes, guides and native study chat coexist.
Preserve private workspace configuration, application/profile isolation and
token secrecy. Verify shutdown, reopening and update recovery in the actual
embedded client; browser-only tests do not qualify desktop integration.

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
