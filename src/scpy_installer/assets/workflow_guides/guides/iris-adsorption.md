# Start IRIS analysis of an adsorption series

Reconstruct a series using a justified adsorption kernel.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- The spectrochempy-iris plugin must be installed, loadable, and expose the required API in this kernel.
- A spectral series with a known experimental variable, units, and a verified row-by-row correspondence.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Where are the actual pressures and units?
- Was equilibrium reached?
- Which region and species-response assumptions are appropriate?

## Variants

- **Langmuir** — An equilibrium Langmuir response is defensible.
- **Condensation ca** — A threshold-response approximation matches the experiment.
- **CO demonstration** — Reproduce the public dataset before adapting its settings.

## Steps

1. Associate every spectrum with its actual pressure and preserve useful secondary coordinates.
2. Choose the kernel and check the meaning of p and q.
3. Define an explicit q grid and initial regularization.
4. Fit and inspect the distribution, reconstruction, and residuals.

## Checks and limitations

- Distinguish spectrum number, acquisition time, and pressure.
- The convention and units of q depend on the kernel; state them.
- Distribution width alone does not establish model-independent physical heterogeneity.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me prepare IRIS analysis of this adsorption series, checking pressures, kernel, and reconstruction. Use English unless I request another language, and respect my preferred explanation level. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. Create a notebook through Jupyter MCP, run it in a fresh kernel, inspect outputs, and save it. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed.
```

## Documentation and examples

- [iris](https://www.spectrochempy.fr/latest/userguide/analysis/iris.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/analysis/iris.py).
- [iris](https://www.spectrochempy.fr/latest/userguide/plugins/iris.html) — guide or reference.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/plugins/iris.rst).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
