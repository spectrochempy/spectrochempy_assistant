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

1. Inspect the live kernel and notebook provenance. Reuse the raw FID from the preceding guide when source and import corrections match. Read only if no suitable raw object exists; never substitute a processed spectrum.
2. Review or edit the enabled processing steps and choose explicit apodization, FFT size and phase settings. Preserve the raw FID.
3. Create or update the processing cells using the verified raw variable and scp.nmr.Experiment. Recompute affected outputs from raw when a processing setting changes; do not reread unchanged input.
4. Inspect the spectrum, phase and axes, compare with the raw signal when useful, and record effective parameters. Retain a notebook executable from a fresh kernel.

## Checks and limitations

- Never correct the receiver delay twice.
- Example phase angles belong to the example data.
- Zero filling samples a denser grid without creating acquired resolution.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me turn this 1D NMR FID into a spectrum with explicit processing and checks of digital-filter correction and phase. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [processing 1d](https://www.spectrochempy.fr/projects/nmr/latest/userguide/processing_1d.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/processing_1d.py).
- [processing 1d details](https://www.spectrochempy.fr/projects/nmr/latest/userguide/processing_1d_details.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/processing_1d_details.py).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
