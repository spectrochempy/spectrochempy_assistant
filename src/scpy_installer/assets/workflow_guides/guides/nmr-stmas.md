# Process an STMAS acquisition

Build an STMAS map with verified indirect timing.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- The spectrochempy-nmr plugin must be installed, loadable, and expose the required API in this kernel.
- A complete experiment folder with acquisition metadata; keep parameter files alongside fid/ser.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Which acquisition and nucleus?
- What indirect increments and effective points are established?
- Which reference and F1 window are intended?

## Variants

- **Public RbNO3 example** — Follow the recipe and its established conventions.
- **User acquisition** — Establish timing and STMAS conventions before processing.

## Steps

1. Read the complete folder and verify indirect timing.
2. Transform F2 and inspect phase.
3. Apply appropriate STMAS shearing.
4. Inspect the RR plane, axes, and a section before export.

## Checks and limitations

- The guide’s use_tdeff and indirect_dwell choices are specific to its acquisition.
- Distinguish transformation from referencing.
- Preserve data before shear for comparison.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me prepare STMAS processing after verifying indirect timing and acquisition-specific conventions. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [stmas](https://www.spectrochempy.fr/projects/nmr/latest/userguide/stmas.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/stmas.py).
  Online page could not be opened during preparation; use the pinned source.
- [stmas details](https://www.spectrochempy.fr/projects/nmr/latest/userguide/stmas_details.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/stmas_details.py).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
