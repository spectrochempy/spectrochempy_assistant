# Process an MQMAS acquisition

Obtain a sheared map with explicit isotropic-axis conventions.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- The spectrochempy-nmr plugin must be installed, loadable, and expose the required API in this kernel.
- A complete experiment folder with acquisition metadata; keep parameter files alongside fid/ser.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Which nucleus, spin, coherence order, and sequence?
- What indirect dwell and referencing are established?
- Which shear settings are justified?

## Variants

- **Public aluminium-27 example** — Reproduce the guide with its example-specific settings.
- **User acquisition** — Check sequence, order, timing, and reference before adapting.
- **Sections and comparison** — Compare the RR plane and sections after phase correction.

## Steps

1. Read the complete acquisition and inspect metadata.
2. Transform F2 and verify a common phase on an informative row.
3. Apply the experiment-specific shearing path.
4. Inspect isotropic/direct axes, RR, and sections before saving the full result.

## Checks and limitations

- Do not copy f1_shift, direct_points, or transform sizes without justification.
- Axis conventions affect the interpretation of shear.
- Check signs and phase before measuring volumes.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me process this MQMAS acquisition with explicit coherence order, shear, and axis references. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [mqmas](https://www.spectrochempy.fr/projects/nmr/latest/userguide/mqmas.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/mqmas.py).
  Online page could not be opened during preparation; use the pinned source.
- [mqmas details](https://www.spectrochempy.fr/projects/nmr/latest/userguide/mqmas_details.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/mqmas_details.py).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
