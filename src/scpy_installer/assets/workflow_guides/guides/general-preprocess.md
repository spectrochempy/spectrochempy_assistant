# Smooth, differentiate, or normalize

Choose preprocessing for a stated analytical purpose.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- Spectral data with identified coordinates and units.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Which noise or effect should be reduced?
- Must amplitudes or areas remain comparable?
- What spacing and resolution does the axis have?

## Variants

- **Smoothing** — Noise interferes with a measurement; peak widths and sampling are checked.
- **Derivative** — The goal justifies differentiation and noise handling.
- **Normalization** — A physical reference or shape comparison justifies losing absolute scale.

## Steps

1. Keep an untreated reference view.
2. Choose one justified operation before composing a chain.
3. Specify window, order, or reference and check their meaning and units.
4. Compare shapes, intensities, and measurements before and after.

## Checks and limitations

- Do not normalize each member of a series intended for amplitude measurements.
- Derivatives amplify noise and change the measured quantity.
- Check that the selected version provides the operation.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me decide whether smoothing, differentiation, or normalization is useful and show the effect of the chosen operation. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [smoothing](https://www.spectrochempy.fr/latest/userguide/processing/smoothing.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/processing/smoothing.py).
  Deployed page not checked during preparation.
- [transformations](https://www.spectrochempy.fr/latest/userguide/processing/transformations.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/processing/transformations.py).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
