# Desktop and interface handoff

Updated 10 December 2026. This is the maintainer's portable resume point for
continuing interface work on a Mac. It synthesizes the delivered product state
and remaining decisions; detailed execution records stay in the maintainer's
central Beads database. Beads is not a contributor dependency.

## Delivered baseline

Product-code baseline: [PR #16](https://github.com/spectrochempy/spectrochempy_assistant/pull/16),
merge `32f1a104c9c99a02e96ab30647ca5fd264514154`. Pull current `origin/main` for
this handoff and any later documentation changes. The
[Desktop prerelease](https://github.com/spectrochempy/spectrochempy_assistant/releases/tag/desktop-v0.1.0-alpha.1)
has separate native Linux x64, Windows x64 and macOS ARM64 installers. It is not
the older standalone-configurator draft `v0.1.0-alpha.1`.

Delivered features include integrated Workspace settings (Software, AI,
Preferences, Recovery, Workspace), native study chats, managed restart/draft
recovery, saved active-guide/step/source context, automatic unambiguous dataset
matching, minimal notebook scaffolds and the shared guide catalogue. Closed
delivery records include `scpy-qsma`, `scpy-xbh1`, `scpy-hbi8`, `scpy-jc49` and
`scpy-ylne`. Do not redo those features based on older future-tense notes.

The Desktop adapter uses pinned upstream JupyterLab Desktop LabView at
`9107ff402a715a38eb82fc04e62a8802614b0b37`, Electron 42.5.0 and electron-builder
26.15.7. It does not launch upstream's generic application, Conda manager or
update service. The Python workspace services remain authoritative.

### Evidence boundaries

| Evidence | What it establishes | What it does not establish |
| --- | --- | --- |
| [Three-platform Desktop CI](https://github.com/spectrochempy/spectrochempy_assistant/actions/runs/48597771386) | Native package installation/copy, real packaged Home/logo, bundled controller/uv and study-creation IPC; Linux sandbox enabled | Full embedded scientific/chat lifecycle, authenticated providers, software rollback, real downloaded-app security or Finder/Dock rendering |
| [General CI](https://github.com/spectrochempy/spectrochempy_assistant/actions/runs/48597771459) | Six existing frontend/docs/contracts/native-configurator checks succeeded for reviewed head `493c5a3` | A real model request or scientific guide qualification |
| Linux isolated embedded-client trials | Retained documents, chats/IDs, drafts and explicit save/manual/cancel across orderly restarts; single-chat completion/missing-receipt regression across three app processes | Windows/macOS equivalence, power-loss recovery or actual package replacement/rollback |

The prerelease's source test-merge `72dbe71` has the same tree as the product
baseline and reviewed head. SHA256/provenance are release assets. Machine-local
Linux evidence is retained outside Git under `.local-state/desktop-packaging-pr16`
in the main checkout, with earlier trials in the retained prototype checkout.
Those directories are not automatically present on the Mac; relocated fixture
metadata contains historical paths and is not a ready-to-run workspace.

## Resume on macOS

1. Read the local workspace instructions, this repository's `AGENTS.md` and
   `CONTRIBUTING.md`, then the
   [interface design skill](../.agents/skills/assistant-interface-design/SKILL.md)
   and [client adapters](../.agents/skills/assistant-interface-design/references/client-adapters.md).
2. Check local changes before updating `main`; fetch/pull with fast-forward only.
   Use a dedicated task worktree from current `origin/main` for authorized work.
   Keep the main checkout available as the reference.
3. Use the prerelease DMG first for the installed-user path on Apple Silicon.
   Record macOS version and `uname -m`. Intel Mac Desktop is not qualified by
   the ARM64 artifact. Signing/notarization and real Gatekeeper download behavior
   are still open.
4. For source work, use a Tk-enabled Python 3.13 and the dependencies in
   CONTRIBUTING. Check Tk before starting; use a disposable profile/workspace.

```sh
python -c "import tkinter; print(tkinter.TkVersion)"
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test,build,docs,frontend]'
python scripts/desktop.py prepare
python scripts/desktop.py start --profile /path/to/disposable-profile \
  --workspace /path/to/disposable-managed-workspace
```

The launcher already selects the macOS Electron binary. Start with the default
sandbox; `--no-sandbox` is only an explicit trusted-content test option, not an
installation fix. An installed app bundles the controller and needs no source
Python. It shares the prototype's profile folder name, intentionally preserving
existing workspace/recovery references. Do not copy Linux absolute workspace
paths or a running profile blindly onto the Mac.

### Source map

| Area | Canonical sources |
| --- | --- |
| Desktop Home/settings/lifecycle | `desktop/main.cjs`, `home.*`, `settings.js`, `lifecycle.cjs`, `session-state.cjs`, `runtime.cjs` |
| Shared workspace services | `src/scpy_installer/desktop_backend.py`, `desktop_settings.py`, `core.py`, `management.py`, `restart.py`, `preferences.py` |
| JupyterLab panel and native chat adapter | `bridge-frontend/assistant-panel.js`, `preferred-ai.js`, `restart-state.js`, `chat-checkpoint.js`, `index.js` |
| Save/detach/recovery protocol | `src/scpy_installer/assets/save_bridge/__init__.py`, `restart.html`, shared restart service and frontend above |
| Guide editorial source | `src/scpy_installer/assets/workflow_guides/catalog.json` and `COMMON.md`; generated views are not another maintained catalogue |
| Native Desktop packaging | `scripts/build_desktop.py`, `desktop_controller.py`, `ci_install_desktop.py`, `.github/workflows/desktop.yml` |
| Scope and user documentation | `docs/desktop.md`, `desktop-installers.md`, `management.md`, `validation.md`, `roadmap.md` |

Rebuild tracked frontend assets with `python scripts/build_save_bridge.py` after
frontend changes. Guide edits use `render_guides.py` and `validate_guides.py`.
The existing guide-workshop session is explicitly owned by another agent;
coordinate before touching its edits or guide sources. No copy of the archived
Assistant runtime or second guide catalogue should be introduced.

## Remaining work

These are maintainer-local task references. Read the current Bead before claiming
it; historical notes may describe stages that were subsequently delivered.

| Task | Remaining scope / next useful step |
| --- | --- |
| `scpy-b51d` P2 | Reorganize the JupyterLab panel on Mac around study/data/guides/chat flows; render and test actual host behavior. Separate from Desktop Home redesign. |
| `scpy-bns9` P3 | Deferred Desktop welcome inspired by JupyterLab Desktop: clear Start/Recent studies, System/Light/Dark (System default), local/offline Help and optional News/docs links. |
| `scpy-9vwy` P2 | Actual Finder/DMG/Dock, Windows shortcuts/taskbar and Linux menu/dock identity; resource existence and Home logo tests do not prove these. Current 150px logo is resampled into native sizes. Distinguish older configurator icon issues. |
| `scpy-2bqd` P2 | Real package replacement/update/rollback, interrupted update/crash/power loss, environment locking, unavailable environments, full native scientific lifecycle and signing/distribution gates. Native preview packaging itself is complete. |
| `scpy-o81u` P3 | Focused authenticated ACP/native chat lifecycle on macOS/Windows, including multiple tabs, attachments, IDs and no automatic replay. Obtain explicit test authorization before provider/model calls. |
| `scpy-anam` P2 | Qualify coherent AI/chat frontend shared packages; Python metadata alone misses federation-range mismatches. Do not blanket-downgrade a working environment or hide warnings. |
| `scpy-5t5z` P3 | Modernize upstream `console-message` handling and restrict optional splash CSS to Lab pages; preserve strict restart-page CSP. Investigate GPU/Wayland/GLib only with relevant native symptoms. |
| `scpy-42tr` P2 | Isolate intermittent Windows Tk initialization failures without skipping failing tests or treating a rerun as a root-cause fix. |
| `scpy-f6va`, `scpy-802l` P1 | Scientific qualification and expansion of general/NMR/IRIS guide variants against recorded installed versions/data. The 24-guide catalogue and MCP runtime are already available. Respect workshop ownership. |
| `scpy-2098` P2 | Record a representative real first-study import/visualization/agent workflow separately from offline fixtures and catalogue availability. |
| `scpy-k8r7` P3 | Historical VS Code feasibility, withdrawn from the active roadmap in favor of Desktop with embedded JupyterLab; no dedicated VS Code extension exists. Colab/RTD publication remain separate decisions. |
| `scpy-8bz3` P2 | Coordinate safe parallel Linux/Mac task-record updates; a Dropbox Dolt backup is not automatic two-writer database merging. |

### Known log messages

User logs after successful Quit contained no new missing-receipt failure, but did
show AI federation range mismatches for react-components, ydoc, collaborative-drive,
persona-manager and chat. The observed installed set included JupyterLab 4.6.7,
Jupyter AI 3.2.0, chat 0.25.3 and persona-manager 0.2.3. This is an investigation
baseline, not a prescription to downgrade or an assertion that all APIs fail.

The blocked style hash `H5I/9OvDu0By1fNvY05t8XWqGnlWOxnqyOjgS/VcOko=` exactly
matches upstream's `#jupyterlab-splash * { display: none; }` injection on every
`dom-ready`, including the neutral restart page. Keep the nonce CSP; scope the
optional animation tweak instead. Packaging can hide Electron's general security
warning without improving the underlying policy. Linux graphics messages and an
upstream deprecated logging callback are distinct from recovery failures.

## Preserve these product contracts

- English interface/default documents; conversation/scientific language follows
  the user's request. Notebook Markdown is minimal unless explicitly requested.
- Stay local. No automatic analysis, notebook execution, provider sign-in or
  draft/model-message submission from selection, reopening or tests.
- Preserve raw data, custom study documents, native chat history/ACP identity
  and unsent inputs. Managed restarts keep explicit Save/manual/Cancel, wait for
  every connected page to detach and refuse active computations/replies.
- Data selection may be a file, an NMR folder or a spectral series. Match a
  unique live dataset automatically; do not make Inspect kernel a prerequisite.
  Multiple matches are context ambiguity, with manual choice only when needed.
- Active guides and editable steps travel through MCP, without pasting long
  instructions into the chat or appending duplicate loading cells. Keep reading
  cells/loaded variables and continue processing copies through public SCP APIs.
- Studies, external source data, application files and the scientific Python
  environment have separate ownership. Preference edits do not restart kernels.
- Complete receipts retain empty metadata, never consumed draft bodies. Missing
  legacy references use Continue/Cancel; unreadable records remain protected.
- Changes require independent review of the exact head and successful applicable
  checks before merge. Publishing/signing/provider tests retain their separate
  authorization boundaries.

## Beads and Dropbox on the Mac

The authoritative project records live in the central maintainer repository.
The existing native backup is Dropbox **`/beads/spectrochempy-maintainer`**;
the separately delivered Mac bootstrap archive is
**`/beads/codex-spectrochempy-mac-beads-2026-12-10.zip`**. Its `BEADS-MAC.md`
contains the verified Beads 1.3.1/embedded-Dolt restoration procedure. Make the
complete backup available offline in Finder; `manifest` alone is not enough.

Use the Mac's actual Dropbox path (often under `~/Library/CloudStorage/Dropbox`)
and the central maintainer checkout; do not reuse Linux absolute paths. For a
fresh initialized, unused database, native restore is `bd backup restore <path>`;
an initialized `bd init` database may require `--force` as documented in the
bootstrap guide. Never use that flag over an active or valuable working database.
JSONL exports are not targets for `bd backup restore`.

Inspect the restored records with commands such as:

```sh
bd -C /path/to/spectrochempy_maintainer show scpy-s2zt
bd -C /path/to/spectrochempy_maintainer show scpy-b51d
bd -C /path/to/spectrochempy_maintainer show scpy-bns9
bd -C /path/to/spectrochempy_maintainer show scpy-2bqd
```

Dropbox synchronizes backup files; it does not merge independently edited Dolt
databases. If Linux agents are still updating the central database, the Mac can
read an isolated restored snapshot and continue code work through Git, but must
not publish a competing full backup. Keep Mac task updates separately until a
coordinated writer handoff or a reviewed issue-scoped/Dolt-remote merge procedure
is agreed (`scpy-8bz3`). Do not change global Linux backup policy or stop other
agents merely to prepare this handoff. After an authorized central mutation run
`bd -C <central-maintainer> backup sync`, then verify Dropbox completion; a
sandboxed client-status probe can be misleading if it cannot reach the daemon.
