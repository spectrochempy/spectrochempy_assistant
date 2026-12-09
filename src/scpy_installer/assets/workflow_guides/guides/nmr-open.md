# Open and display an NMR FID or processed spectrum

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

1. Inspect the selected acquisition path and the live kernel. Reuse an existing raw dataset only when source, domain, coordinates and import options match; otherwise choose the supported reader and load once.
2. For a FID, inspect the time axis and show the untransformed signal. For processed data, display the spectrum without applying another Fourier transform.
3. Keep the raw variable unchanged and record its source, import options and kernel identity for the following guide.

## Checks and limitations

- Distinguish carrier-relative frequency from referenced chemical shift.
- Successful reading does not qualify every processing path for the format.
- Verify supported profiles before offering a transformation.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me open my NMR data and determine whether they are raw, processed, or a series before computing anything. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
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
