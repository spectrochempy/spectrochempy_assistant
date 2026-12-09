# Integrate one or more bands

Measure areas over reproducible spectral regions.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- Spectral data with identified coordinates and units.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- What are the physical bounds and units?
- What background and overlaps are present?
- What comparison or calibration is available?

## Variants

- **One band** — An isolated region with controlled background.
- **Multiple regions** — Separately defined and named windows.
- **Series** — Consistent windows and comparable intensity scales.

## Steps

1. Display the selected regions and verify included points.
2. Explicitly define background correction if needed.
3. Integrate using the chosen public method.
4. Produce a table and an evolution plot when the experimental coordinate is known.

## Checks and limitations

- Check axis direction and spacing.
- An area has intensity × coordinate units; it is not automatically a concentration.
- Check sensitivity to bounds and neighbouring bands.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me measure the band areas I specify, showing the windows and background assumptions. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [peak integration](https://www.spectrochempy.fr/latest/userguide/analysis/peak_integration.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/analysis/peak_integration.py).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
