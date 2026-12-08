# Turn a FID into a 1D NMR spectrum

Build traceable 1D processing and inspect phase.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- The spectrochempy-nmr plugin must be installed, loadable, and expose the required API in this kernel.
- A complete experiment folder with acquisition metadata; keep parameter files alongside fid/ser.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Has the receiver digital filter already been corrected?
- What line broadening, FFT size, and phase are appropriate?
- What ppm reference is established?

## Variants

- **Explicit processing** — Choose apodization, FFT, and phase for these data.
- **Manual or automatic phase** — Compare shapes and signs over multiple regions.
- **TopSpin replay** — A supported recipe and compatible parameters are present.

## Steps

1. Read the FID and record corrections applied during import.
2. Choose apodization and transform size.
3. Process through scp.nmr.Experiment and verify phase and axes.
4. Retain raw data and the result for comparison and saving.

## Checks and limitations

- Never correct the receiver delay twice.
- Example phase angles belong to the example data.
- Zero filling samples a denser grid without creating acquired resolution.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me turn this 1D NMR FID into a spectrum with explicit processing and checks of digital-filter correction and phase. Use English unless I request another language, and respect my preferred explanation level. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. Create a notebook through Jupyter MCP, run it in a fresh kernel, inspect outputs, and save it. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed.
```

## Documentation and examples

- [processing 1d](https://www.spectrochempy.fr/projects/nmr/latest/userguide/processing_1d.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/processing_1d.py).
- [processing 1d details](https://www.spectrochempy.fr/projects/nmr/latest/userguide/processing_1d_details.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/processing_1d_details.py).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
