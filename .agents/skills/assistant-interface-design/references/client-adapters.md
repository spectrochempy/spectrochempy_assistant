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

Browse data opens the host file browser. A selected file or acquisition folder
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
