# Validation records

The initial Linux checks are summarized in [VALIDATION.md](../VALIDATION.md).
GitHub Actions results are the authority for each pushed revision. Local
prototype logs and machine-specific migration records are retained outside the
published source tree. No authenticated AI model or scientific-guide execution
qualification is implied by unit, packaging or GUI tests.

## Independent MCP

Build the Lab assets before building the wheel. Install the wheel with its
`mcp` extra into a separate environment, then initialize a disposable project
using the [extension guide](../docs/extension.md). Run the headless checks first.

1. With the grant disabled, verify that the client cannot connect while the
   project remains usable in JupyterLab. Enable the grant, run the stdio agent
   with `--saved-only` before starting JupyterLab, and read the context and
   notes of a saved study. Revocation must prevent further reads.
2. Start local JupyterLab and create or open two disposable studies. Share both
   notebooks individually, edit one cell manually, and read both notebooks
   concurrently using two MCP clients. Verify that the draft belongs only to
   the intended study and that edits and execution are denied by default.
3. Enable again with `--edit --execute`, reconnect and share the notebooks
   again. Insert and execute a cell in one study, read its text and PNG output,
   and inspect a live SpectroChemPy dataset. Reuse an outdated revision and
   check that the notebook is unchanged. Save explicitly, confirm the notebook
   on disk, then modify the disposable file from a second process and verify
   that a new agent save reports a disk conflict.
4. Unshare or close a notebook and check that its handle still identifies the
   study while live operations report that no document is shared. Reusing the
   same handle after restarting the server must fail. Reopen the study and
   share the notebook again.
5. In a disposable project, revert a shared notebook from the same study and
   verify that it remains shared. Replace the study ID on disk at the same
   path, revert again in the existing tab, then restore the original ID on
   disk. Verify that live calls report no shared document and that the
   retained tab must be reopened before it can be shared again.

`tests/test_standalone.py` covers the project, wheel, rights defaults,
revocation and unambiguous routing. The Desktop renderer and adapter tests
are under `desktop/`. Test adaptive focus with a panel that already persists
a focus. A study without a saved focus returns an empty focus.
