# Explore a mixture with MCR-ALS

Decompose a series under scientifically justified constraints.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- Spectral data with identified coordinates and units.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- How many contributions are plausible?
- Which constraints or references are available?
- Is the signal compatible with a bilinear model?

## Variants

- **Exploratory** — Compare component count and initialization.
- **Known references** — Verify reference spectra and alignment.
- **Constrained** — Justify non-negativity or other constraints for each factor.

## Steps

1. Inspect apparent rank and prepare the series.
2. Choose and record initialization and constraints.
3. Fit and inspect reconstruction, residuals, and convergence.
4. Compare initializations and discuss ambiguity.

## Checks and limitations

- Factors may be non-unique and are not automatically identified chemical species.
- Numerical convergence does not establish chemical relevance.
- Do not silently change constraints to obtain a desired result.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me explore this mixture with MCR-ALS, making constraints and ambiguities explicit. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [mcr als](https://www.spectrochempy.fr/latest/userguide/analysis/mcr_als.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/analysis/mcr_als.py).
- [mcr fixed references](https://www.spectrochempy.fr/latest/userguide/analysis/mcr_fixed_references.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/analysis/mcr_fixed_references.py).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
