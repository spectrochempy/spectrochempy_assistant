# Analyze a CP contact-time series

Measure band evolution and compare buildup models.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- The spectrochempy-nmr plugin must be installed, loadable, and expose the required API in this kernel.
- A complete experiment folder with acquisition metadata; keep parameter files alongside fid/ser.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Where are the measured contact times?
- Are acquisition conditions and intensity scales comparable?
- Which bands and models should be compared?

## Variants

- **Band areas** — Use fixed windows and physical contact times.
- **Buildup–decay fit** — State assumptions and parameters.
- **Model comparison** — Fit each model to the same measured areas.

## Steps

1. Extract contact times from metadata and sort data and times together.
2. Process with a common phase and intensity scale.
3. Integrate fixed windows and save areas.
4. Fit chosen models and compare residuals.

## Checks and limitations

- Experiment number is not contact time.
- Check scan counts, recycle delay, and receiver scaling.
- Parameters describe effective model timescales rather than unique chemical assignments.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me analyze this CP series using actual contact times and compare models without changing the measured areas between fits. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [cp buildup](https://www.spectrochempy.fr/projects/nmr/latest/userguide/cp_buildup.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/cp_buildup.py).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
