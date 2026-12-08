# Compare IRIS kernels, grids, and solvers

Assess sensitivity to analysis assumptions.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- The spectrochempy-iris plugin must be installed, loadable, and expose the required API in this kernel.
- A spectral series with a known experimental variable, units, and a verified row-by-row correspondence.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Which alternative physical assumptions are plausible?
- Which settings must remain fixed?
- Does this comparison include a version migration?

## Variants

- **Kernels** — Compare physically defensible response laws only.
- **q grids** — Examine bounds and resolution without inventing information.
- **Solvers or versions** — Preserve exact inputs and configurations for migration comparisons.

## Steps

1. Fix one dataset and common preprocessing.
2. Define variants and the regularization strategy for each.
3. Use compare_kernels or batch_iris only when provided by the installed version.
4. Compare reconstruction, residuals, stability, and cost and save configurations.

## Checks and limitations

- The lowest RSS does not by itself choose a physical law.
- More grid points do not create experimental resolution.
- workers and optional solvers are not interchangeable; verify backend and dependencies.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me compare IRIS assumptions with fixed input data and explicit kernels, grids, regularization, and solvers. Use English unless I request another language, and respect my preferred explanation level. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. Create a notebook through Jupyter MCP, run it in a fresh kernel, inspect outputs, and save it. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed.
```

## Documentation and examples

- [iris](https://www.spectrochempy.fr/latest/userguide/analysis/iris.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/analysis/iris.py).
- [iris](https://www.spectrochempy.fr/latest/userguide/plugins/iris.html) — guide or reference.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/plugins/iris.rst).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
