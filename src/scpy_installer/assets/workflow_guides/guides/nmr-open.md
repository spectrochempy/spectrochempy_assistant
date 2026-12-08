# Open raw or processed NMR data

Identify the data domain and obtain a faithful display.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- The spectrochempy-nmr plugin must be installed, loadable, and expose the required API in this kernel.
- A complete experiment folder with acquisition metadata; keep parameter files alongside fid/ser.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Which vendor, format, and nucleus?
- Is the input a FID/ser or an already processed spectrum?
- Are acquisition parameters and references present?

## Variants

- **Processed spectrum** — Read spectral data and verify axes.
- **1D FID** — Inspect the time-domain signal before the 1D processing guide.
- **2D acquisition or series** — Distinguish an indirect dimension from a series variable.

## Steps

1. Choose scp.nmr.read and keep the complete experiment folder.
2. Inspect domain, dimensions, complex components, and metadata.
3. Check axis units and referencing.
4. Display without Fourier-transforming an already processed spectrum.

## Checks and limitations

- Distinguish carrier-relative frequency from referenced chemical shift.
- Successful reading does not qualify every processing path for the format.
- Verify supported profiles before offering a transformation.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me open my NMR data and determine whether they are raw, processed, or a series before computing anything. Use English unless I request another language, and respect my preferred explanation level. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. Create a notebook through Jupyter MCP, run it in a fresh kernel, inspect outputs, and save it. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed.
```

## Documentation and examples

- [reading data](https://www.spectrochempy.fr/projects/nmr/latest/userguide/reading_data.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/reading_data.py).
  Deployed page not checked during preparation.
- [reader workflows](https://www.spectrochempy.fr/projects/nmr/latest/userguide/reader_workflows.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/reader_workflows.py).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
