# Measure recovery and estimate an apparent T1

Relate signed areas to experimental recovery delays.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- The spectrochempy-nmr plugin must be installed, loadable, and expose the required API in this kernel.
- A complete experiment folder with acquisition metadata; keep parameter files alongside fid/ser.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Which recovery or inversion sequence was used?
- Where are the delays and their units?
- What model and uncertainty estimates are justified?

## Variants

- **Recovery curve** — Measure and plot areas without fitting.
- **Apparent T1 fit** — Choose a model appropriate to the sequence.
- **Multiple regions** — Use common treatment and a fixed window per region.

## Steps

1. Read actual delays and associate them with spectra.
2. Process each FID with a coherent phase and common scale.
3. Integrate fixed windows.
4. Fit only after checking the response law, then inspect residuals and uncertainties.

## Checks and limitations

- Do not normalize each spectrum to its maximum.
- A recovery-delay axis is not an indirect Fourier dimension.
- Preserve signs required by the response law and distinguish measured areas from fitted T1.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me build an NMR recovery curve and, if metadata support it, estimate an apparent T1. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [relaxation t1](https://www.spectrochempy.fr/projects/nmr/latest/userguide/relaxation_t1.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/relaxation_t1.py).
  Deployed page not checked during preparation.
- [recovery details](https://www.spectrochempy.fr/projects/nmr/latest/userguide/recovery_details.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/recovery_details.py).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
