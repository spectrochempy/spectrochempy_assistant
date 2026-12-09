# Select and process Multiplex SPAM data

Extract a recorded coherence and build a sheared map.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- The spectrochempy-nmr plugin must be installed, loadable, and expose the required API in this kernel.
- A complete experiment folder with acquisition metadata; keep parameter files alongside fid/ser.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Which phase cycle and selected coherence order?
- Are pairs and increments complete?
- What selection and F1 conventions are established?

## Variants

- **Public 3Q example** — Use the guide’s qualified paired cycle.
- **Other coherence** — Only if the recorded cycle and installed version support selection.

## Steps

1. Read the acquisition and inspect the phase cycle.
2. Select the coherence through the public facade.
3. Transform F2, verify phase, and shear.
4. Inspect RR, axes, and sections and record the selected order.

## Checks and limitations

- Do not offer 5Q merely because 3Q processing works.
- Channel count and recorded cycle determine selection.
- F1 shifts are acquisition-specific.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me select a coherence from this Multiplex SPAM acquisition and process it using the documented conventions. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [multiplex spam](https://www.spectrochempy.fr/projects/nmr/latest/userguide/multiplex_spam.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/multiplex_spam.py).
  Online page could not be opened during preparation; use the pinned source.
- [multiplex spam details](https://www.spectrochempy.fr/projects/nmr/latest/userguide/multiplex_spam_details.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/multiplex_spam_details.py).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
