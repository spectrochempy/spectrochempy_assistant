# NMR baseline correction and integration

Measure resonances after checking phase and background.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- The spectrochempy-nmr plugin must be installed, loadable, and expose the required API in this kernel.
- A complete experiment folder with acquisition metadata; keep parameter files alongside fid/ser.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Are peaks signed or all positive?
- Which regions and reference standard are intended?
- Do acquisition and sample preparation support quantitative comparison?

## Variants

- **Relative areas** — Use a common treatment and comparable scale.
- **Series** — Use consistent regions and phase across acquisitions.
- **Calibrated quantification** — Make the standard and experimental assumptions explicit.

## Steps

1. Inspect the phased spectrum and choose regions.
2. Compare background methods suited to any negative peaks.
3. Integrate while preserving coordinates and units.
4. Inspect sensitivity to bounds, overlap, and background.

## Checks and limitations

- A magnitude map does not replace signed absorption data for area measurements.
- Do not automatically convert an area to concentration or population.
- Do not apply SNIP without inspection when negative peaks carry information.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me correct the background and measure these NMR resonances, justifying windows and quantitative limitations. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [baseline](https://www.spectrochempy.fr/projects/nmr/latest/userguide/baseline.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/baseline.py).
  Deployed page not checked during preparation.
- [analysis](https://www.spectrochempy.fr/projects/nmr/latest/userguide/analysis.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/analysis.py).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
