# Validation and current limits

The inherited prototype was exercised on Linux with JupyterLab 4.6.7,
SpectroChemPy 1.4.0 and a private Python 3.13 scientific environment. The 24-guide
panel was tested in an isolated Chromium browser: reference opening, clipboard
fallback, French requests, adaptation, provenance and preservation of edited
copies. No authenticated AI model requests were performed. The guide catalogue
has not undergone scientific execution qualification.

The standalone repository adds local packaging, test and documentation checks.
See VALIDATION.md in the repository root for the initial local qualification.
Machine-specific historical receipts are retained outside the source tree.

The latest local chat trial used Linux, JupyterLab 4.6.7, Jupyter Chat 0.25.3
and persona-manager 0.2.3 in an isolated browser/server. Two offline test personas
verified message routing, native model options, separate study histories and
drafts, and remembered connector selection after browser reload and server
restart. An unavailable remembered connector was shown without a fallback.
Study chats remained in the right sidebar beside the notebook. The Assistant
panel also loaded with optional chat/AI frontend packages excluded from discovery.
These are direct interface tests, not authenticated Codex/Claude/Mistral/OpenCode
model trials. The experimental small local model has been withdrawn.

An earlier native collaborative-chat trial duplicated history when the server
restarted while its browser retained live Yjs documents. Managed configuration
restarts now unload those pages through an authenticated waiting page before
shutdown, then reopen them against a new server generation. Linux trials kept
two browser tabs open with two study chats, compared message IDs and bodies
before and after reconnection, and checked that offline personas received no
replayed messages. Three independent unsent drafts and per-chat connector
choices were restored. Recovery no longer depends on browser session storage.
Two consecutive restarts exercised **Save and continue** and **I have saved -
continue**, including an unsent file attachment. A harmless fixture configuration
operation used the real save bridge, `apply_change`, launcher, shutdown and
startup code; it did not upgrade scientific dependencies. Under concurrent GUI
test load, JupyterLab also displayed its native slow-document-loading warning;
continuing preserved the restored documents and drafts.
This qualifies the managed handover, not an abrupt crash or an external server
restart that bypasses it. Authenticated external-model recovery and native
Windows/macOS behavior remain untested.

GitHub Actions definitions cover Linux, Windows and macOS. Their checks must be
assessed for the pushed revision; a workflow definition alone is not validation.
Routine CI checks unit tests, packaging and native GUI startup on each platform.
Full scientific installation and real-user workflows on macOS/Windows still
need qualification. A workflow definition alone does not establish a pass.

The separate Desktop installer matrix subsequently passed native installation,
packaged Home/logo, frozen controller/uv and study-creation IPC on Linux x64
(sandbox enabled), Windows x64 and macOS ARM64; see the
[Desktop preview's exact evidence and limits](releases/desktop-v0.1.0-alpha.1.md).
These are distinct from the configurator GUI checks and from full embedded
scientific/agent workflows. Apple signing/notarization, Windows signing and
real downloaded-app Gatekeeper/SmartScreen behavior remain unqualified.

The configurator has pinned direct dependencies but does not yet ship a fully
locked offline scientific environment. Development installs record their actual
revision. Restore points are local software recovery, not data backup. Linked
data remain writable. AI services and their account permissions are optional
external dependencies. Colab is not configured by this prototype.

Initial scientific environment installation and later installation of the AI
interface require prebuilt wheels for runtime dependencies. The resolver can
select an older compatible transitive dependency when its newest release has no
wheel for the target Python/platform, rather than trying to compile it locally.
This also applies to the x64 application running on Apple Silicon via Rosetta.
Explicit development-source builds remain separate. This policy does not yet
cover all subsequent plugin installations and software updates.

The runtime-wheels CI job resolves the base and AI profiles for all four release
targets without source builds. Reproduce a target check with
`python scripts/check_profile_wheels.py --platform x86_64-apple-darwin --output build/runtime-wheels`.
Use `--macos-version 12.0` or `--macos-version 27.0` to check wheel availability
for an older Intel system or the version reported in the Rosetta failure;
this does not change the application's supported macOS versions.
These are dependency-resolution checks, not execution on macOS, Rosetta or
Windows. A successful native installation and fresh-kernel notebook remain
separate qualification steps. This fix requires a rebuilt installer; previously
downloaded installers retain their original setup behavior.

Historical Tk-based Windows CI exhibited intermittent Tcl init.tcl failures
while repeatedly creating test windows. Those observations remain valid for the
older builds. Retiring that interface and excluding Tcl/Tk from new controllers
does not identify or retroactively fix their root cause. New Electron artifacts
need their own native qualification.
