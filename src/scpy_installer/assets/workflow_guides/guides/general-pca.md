# Explore a series with PCA

Summarize variability and inspect observations and spectral contributions.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- Spectral data with identified coordinates and units.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- What is one observation?
- Which masks, regions, or observations should be excluded, and why?
- Is centering or scaling justified?

## Variants

- **Unscaled exploration** — Inspect variability at the measured scale.
- **Centered or scaled** — State the choice and compare with a reference.
- **Group comparison** — Use real metadata without implying a validated classifier.

## Steps

1. Check observation and variable orientation and their coordinates.
2. Define regions, preprocessing, and the number of components to inspect.
3. Fit PCA and inspect explained variance, scores, and loadings.
4. Inspect reconstruction, residuals, and unusual observations.

## Checks and limitations

- Score separation does not prove causation or predictive performance.
- Do not discard an outlier without a reason.
- Record preprocessing and remaining variance.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me explore this series with PCA and interpret scores, loadings, and residuals cautiously. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [pca](https://www.spectrochempy.fr/latest/userguide/analysis/pca.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/analysis/pca.py).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
