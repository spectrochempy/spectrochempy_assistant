# Build a PLS calibration

Relate spectra to a reference quantity with separate validation.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- Spectral data with identified coordinates and units.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Where are reference values, units, and uncertainties?
- Which repeats belong to the same sample?
- Is an independent test set or grouped split possible?

## Variants

- **Demonstration** — Example data and illustrative metrics.
- **Real calibration** — Reliable references and a split defined before tuning.
- **Prediction** — Compatible new inputs and a checked applicability domain.

## Steps

1. Align each spectrum with its reference unambiguously.
2. Define validation splits while respecting sample groups.
3. Fit preprocessing and select components using training and internal validation only.
4. Report error, bias, and residuals on held-out data.

## Checks and limitations

- Avoid leakage between repeats and through preprocessing.
- Training error is not future prediction performance.
- Preserve units, concentration domain, and extrapolation limits.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me build a PLS calibration with leakage-free splitting and an independent evaluation. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [pls](https://www.spectrochempy.fr/latest/userguide/analysis/pls.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/analysis/pls.py).

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
