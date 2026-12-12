# Developing the Assistant

This standalone repository contains the optional configurator, JupyterLab panel,
and bundled workflow guides. SpectroChemPy algorithms remain in the core package.
The legacy Assistant is a separate archived repository.

Use Python 3.13 for development and controller builds:

```sh
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e ".[test,build,docs,frontend]"
python -m pytest tests -q
python -m sphinx -W --keep-going -b html docs docs/_build/html
```

Python tests are headless. Electron UI checks need a display (Xvfb on Linux).
Native artifacts must be
built on their target OS. Downloading and executing a private scientific profile
is a separate integration test, not part of the ordinary offline unit suite.

Node 24/npm are needed for Lab frontend and Electron Desktop builds. Prepare
the pinned upstream as described in [Desktop development](docs/desktop.md):

```sh
python scripts/build_save_bridge.py
python scripts/build_desktop.py --upstream /path/to/prepared-jupyterlab-desktop --work-dir build/desktop --output desktop-artifacts
```

The frontend build installs the npm lockfile and replaces tracked prebuilt assets.
Inspect and stage both sources and outputs. Python wheels include the prebuilt
frontend, so normal users do not need Node.

## Workflow guide sources

The only maintained guide catalogue lives in
`src/scpy_installer/assets/workflow_guides/` in this repository. Edit
`catalog.json` for guide content and `COMMON.md` for shared guidance, then run:

```sh
python scripts/render_guides.py
python scripts/validate_guides.py
```

`guides/*.md` and `INDEX.md` are generated views, committed for direct reading
and packaging; do not edit them separately. When removing a catalogue entry,
also remove its obsolete generated Markdown file. The validator rejects stale,
missing, or extra generated files, and CI runs it before packaging. No external
catalogue directory or synchronization step is needed. The same assets are used
by the configurator, JupyterLab panel and built distributions. Existing study
copies must never be overwritten by a catalogue refresh.

The provenance manifest records the original scientific documentation sources.
Optional `--core-root` and `--nmr-root` arguments to the validator check their
pinned Git contents, independently of the current documentation in those
checkouts. This does not execute or scientifically qualify a workflow.

Validate packaging with `python -m build` and `python scripts/check_wheel.py dist`.
The CI also installs the built wheel in an isolated environment. The manually
triggered full-profile CI job runs installation, a fresh-kernel notebook and
uninstallation while checking that study files and external data survive.
No test signs into an AI account or invokes a paid model.

Use descriptive changes and the SpectroChemPy prefixes (ENH, FIX, DOC, TEST, CI,
DEV, MAINT). Keep user documentation in docs/ and shareable validation summaries in
validation/. Internal implementation notes and handoffs belong in the separate
maintainer repository. Keep machine-specific logs local. State scientific
limitations explicitly. Do not commit machine paths, credentials, personal
studies or test environments. The maintainer controls commits and publication.

For interface work, use the repository's
[assistant-interface-design skill](.agents/skills/assistant-interface-design/SKILL.md).
It covers common behavior, configurator/JupyterLab adapters and the planned
VS Code path; update its guidance when trial feedback changes a product decision.
