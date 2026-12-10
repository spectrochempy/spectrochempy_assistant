# Build and verify a DOSY map

Relate resonances to diffusion while checking the inversion.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- The spectrochempy-nmr plugin must be installed, loadable, and expose the required API in this kernel.
- A complete experiment folder with acquisition metadata; keep parameter files alongside fid/ser.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Which spectral region and D range are relevant?
- Are the PFG series and b-values qualified?
- What noise and regularization are present?

## Variants

- **Discovery example** — Reproduce the public dataset before adapting settings.
- **User data** — Use a supported acquisition and validated b-values.
- **Sensitivity** — Compare D ranges and inversion settings without changing measured signals.

## Steps

1. Check the series as in the PFG guide.
2. Define region, D domain, and explicit parameters.
3. Generate map and reconstruction.
4. Inspect residuals and stability to settings.

## Checks and limitations

- An extra spot does not establish an extra species.
- Distribution widths depend on noise and regularization.
- Preserve relative intensities throughout the series.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me build a DOSY map and check reconstruction, residuals, and stability before assigning features. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [diffusion dosy](https://www.spectrochempy.fr/projects/nmr/latest/userguide/diffusion_dosy.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/diffusion_dosy.py).
  Deployed page not checked during preparation.
- [diffusion details](https://www.spectrochempy.fr/projects/nmr/latest/userguide/diffusion_details.html) — guide or reference.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/diffusion_details.rst).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
