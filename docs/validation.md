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

Linux trials exercised the managed handover between JupyterLab sessions.
The tests used disposable workspaces and restarted the server without
changing scientific packages. Abrupt crashes and externally initiated
restarts require separate testing.

GitHub Actions definitions cover Linux, Windows and macOS. Their checks must be
assessed for the pushed revision; a workflow definition alone is not validation.
Routine CI checks unit tests, packaging and native GUI startup on each platform.
Full scientific installation and real-user workflows on macOS/Windows still
need qualification. A workflow definition alone does not establish a pass.

The separate Desktop installer matrix subsequently passed native installation,
packaged Home/logo, frozen controller/uv and study-creation IPC on Linux x64
(sandbox enabled), Windows x64 and macOS ARM64; see the
[Desktop preview's exact evidence and limits](releases/desktop-v0.1.0-alpha.1.md).
Full scientific workflows and agent interactions require separate tests.
Apple signing/notarization, Windows signing and
real downloaded-app Gatekeeper/SmartScreen behavior remain unqualified.

Desktop pins direct dependencies. Installing the scientific environment
requires a network connection. Development installs record their actual
revision. Restore points are local software recovery, not data backup. Linked
data remain writable. AI services and their account permissions are optional
external dependencies. Colab is not configured by this prototype.

The initial installation requires prebuilt wheels for runtime dependencies. The resolver can
select an older compatible transitive dependency when its newest release has no
wheel for the target Python/platform, rather than trying to compile it locally.
This also applies to the x64 application running on Apple Silicon via Rosetta.
Explicit development-source builds remain separate. This policy does not yet
cover all subsequent plugin installations and software updates.

The runtime-wheels CI job resolves the scientific runtime profile for all four release
targets without source builds. Reproduce a target check with
`python scripts/check_profile_wheels.py --platform x86_64-apple-darwin --output build/runtime-wheels`.
Use `--macos-version 12.0` or `--macos-version 27.0` to check wheel availability
for an older Intel system or the version reported in the Rosetta failure;
this does not change the application's supported macOS versions.
These are dependency-resolution checks, not execution on macOS, Rosetta or
Windows. A successful native installation and fresh-kernel notebook remain
separate qualification steps. This fix requires a rebuilt installer; previously
downloaded installers retain their original setup behavior.
