# Correct a baseline

Separate background drift from the signal of interest.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- Spectral data with identified coordinates and units.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Which region contains the signal?
- Are negative peaks or broad bands expected?
- Which regions are known to represent background?

## Variants

- **Rubberband** — A lower envelope is appropriate for the signal shape.
- **Polynomial** — Background regions and polynomial degree can be justified.
- **AsLS or another reweighted model** — The installed version exposes the model and parameters; check the expected asymmetry.

## Steps

1. Plot raw data and identify the background problem.
2. Define the method and explicit regions or parameters.
3. Estimate the baseline on a copy.
4. Overlay raw data, baseline, and corrected data on a common scale.

## Checks and limitations

- A broad band may be real signal.
- Check negative peaks, boundaries, and area distortions.
- Do not increase polynomial degree to follow peaks.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me compare suitable baseline corrections and apply the one we choose. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [baseline](https://www.spectrochempy.fr/latest/userguide/processing/baseline.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/processing/baseline.py).
- [reweighted baseline](https://www.spectrochempy.fr/latest/userguide/processing/reweighted_baseline.html) — guide or reference.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/processing/reweighted_baseline.rst).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
