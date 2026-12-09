# Explore a kinetic distribution with IRIS

Test whether a first-order response describes spectral evolution.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- The spectrochempy-iris plugin must be installed, loadable, and expose the required API in this kernel.
- A spectral series with a known experimental variable, units, and a verified row-by-row correspondence.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Are times and their origin known?
- Does a reactant disappear or a product appear?
- Do intermediates rise and then fall?

## Variants

- **First-order reactant** — Decay is compatible with reactant-first-order.
- **First-order product** — Growth is compatible with product-first-order.
- **Nonmonotonic response** — A custom kernel is needed; do not force a monotonic law.

## Steps

1. Verify times, units, and amplitudes without independent normalization.
2. Compare observed evolution with the kernel’s response law.
3. Define the parameter grid and regularization.
4. Inspect residuals along time and spectral coordinates.

## Checks and limitations

- Contributions are non-negative and follow the chosen kernel.
- Simultaneous growth and disappearance may reveal only net changes.
- Do not automatically interpret a distribution as a reaction mechanism.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me check whether first-order IRIS inversion is appropriate for this kinetic series before fitting it. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [iris](https://www.spectrochempy.fr/latest/userguide/analysis/iris.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/analysis/iris.py).

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
