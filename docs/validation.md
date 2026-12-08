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

GitHub Actions definitions cover Linux, Windows and macOS. Their checks must be
assessed for the pushed revision; a workflow definition alone is not validation.
Routine CI checks unit tests, packaging and native GUI startup on each platform.
Full scientific installation and real-user workflows on macOS/Windows still
need qualification. A workflow definition alone does not establish a pass. Apple signing/notarization and Windows signing are not configured.

The configurator has pinned direct dependencies but does not yet ship a fully
locked offline scientific environment. Development installs record their actual
revision. Restore points are local software recovery, not data backup. Linked
data remain writable. AI services and their account permissions are optional
external dependencies. Colab is not configured by this prototype.

Windows CI has also exhibited intermittent Tcl init.tcl initialization failures
while repeatedly creating test windows. A single-job rerun passed for an earlier
revision; that does not establish a root cause or guarantee later runs. Keep the
failed attempt visible, inspect the exact-head checks, and investigate recurrence.
