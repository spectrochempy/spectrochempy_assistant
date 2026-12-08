# Developing the Assistant

This standalone repository contains the optional configurator, JupyterLab panel,
and bundled workflow guides. SpectroChemPy algorithms remain in the core package.
The legacy Assistant is a separate archived repository.

Use Python 3.13 with Tk support for development and native builds:

```sh
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e ".[test,build,docs,frontend]"
python -m pytest tests -q
python -m sphinx -W --keep-going -b html docs docs/_build/html
```

Linux GUI tests need a display (`xvfb-run -a python -m pytest tests -q` on CI).
Missing Tk/display is not a successful GUI validation. Native artifacts must be
built on their target OS. Downloading and executing a private scientific profile
is a separate integration test, not part of the ordinary offline unit suite.

Node 24/npm are needed only to rebuild the frontend:

```sh
python scripts/build_save_bridge.py
python scripts/build.py --work-dir build/native --output dist
```

The frontend build installs the npm lockfile and replaces tracked prebuilt assets.
Inspect and stage both sources and outputs. Python wheels include the prebuilt
frontend, so normal users do not need Node. Catalogue snapshots are bundled;
`python scripts/sync_guides.py --source /path/to/workspace-guides` refreshes them.
Existing study copies must never be overwritten by a catalogue refresh.

Validate packaging with `python -m build` and `python scripts/check_wheel.py dist`.
The CI also installs the built wheel in an isolated environment. The manually
triggered full-profile CI job runs installation, a fresh-kernel notebook and
uninstallation while checking that study files and external data survive.
No test signs into an AI account or invokes a paid model.

Use descriptive changes and the SpectroChemPy prefixes (ENH, FIX, DOC, TEST, CI,
DEV, MAINT). Keep user documentation in docs/, implementation notes in
maintainers/, shareable validation summaries in validation/. Keep machine-specific logs local. State scientific
limitations explicitly. Do not commit machine paths, credentials, personal
studies or test environments. The maintainer controls commits and publication.

For interface work, use the repository's
[assistant-interface-design skill](.agents/skills/assistant-interface-design/SKILL.md).
It covers common behavior, configurator/JupyterLab adapters and the planned
VS Code path; update its guidance when trial feedback changes a product decision.
