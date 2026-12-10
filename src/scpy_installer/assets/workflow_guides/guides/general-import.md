# Import, inspect, and visualize

Understand a file before applying any processing.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- Spectral data with identified coordinates and units.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- What instrument and format produced the file?
- Is this one spectrum, a series, or an image?
- What does each axis represent, and which display would be useful?

## Variants

- **Single file** — A public reader supports the format.
- **Series** — The experimental coordinates and spectrum order are established.
- **Map or image** — Spatial and spectral dimensions are identified.

## Steps

1. Choose the documented reader and retain the raw object.
2. Inspect dimensions, coordinates, units, masks, and metadata.
3. Select a readable plot and a region in physical coordinates.
4. Save a native copy and provenance if requested.

## Checks and limitations

- Do not label unknown intensity as absorbance.
- Do not invent time, pressure, or concentration from indices.
- For a large series, prefer a map or a selection over an unreadable legend.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me open my spectral file and choose a suitable display without applying a treatment. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [import](https://www.spectrochempy.fr/latest/userguide/importexport/import.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/importexport/import.py).
- [readers](https://www.spectrochempy.fr/latest/userguide/importexport/readers.html) — guide or reference.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/importexport/readers.rst).
  Deployed page not checked during preparation.
- [overview](https://www.spectrochempy.fr/latest/userguide/plotting/overview.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/plotting/overview.py).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
