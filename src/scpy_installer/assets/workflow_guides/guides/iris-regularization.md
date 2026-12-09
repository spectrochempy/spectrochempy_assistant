# Choose and discuss IRIS regularization

Explore the tradeoff between residual error and roughness.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- The spectrochempy-iris plugin must be installed, loadable, and expose the required API in this kernel.
- A spectral series with a known experimental variable, units, and a verified row-by-row correspondence.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Which kernel and grid are fixed?
- What noise estimate is available?
- Which solver and regularization bounds are used?

## Variants

- **Fixed grid** — First cover several smoothing regimes.
- **Adaptive search** — Use motivated bounds that bracket an identifiable bend.
- **No regularization** — Use as a sensitivity comparison while retaining non-negativity.

## Steps

1. Keep data, kernel, and grid fixed for comparison.
2. Evaluate a fixed grid and inspect RSS, roughness, and L-curve.
3. Refine a justified range if a bend is identifiable.
4. Compare distributions and reconstructions at neighbouring strengths.

## Checks and limitations

- Do not copy a solution index from the guide; identify the current fit’s solution.
- In the documented API, a three-value reg_par specifies a logarithmic grid; verify the installed contract.
- An L-curve bend does not establish a unique physical solution.
- Record the solver because changes can affect results.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me explore IRIS regularization on an explicit grid and compare several solutions rather than automatically choosing an attractive map. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [iris](https://www.spectrochempy.fr/latest/userguide/analysis/iris.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/analysis/iris.py).
- [iris](https://www.spectrochempy.fr/latest/userguide/plugins/iris.html) — guide or reference.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/plugins/iris.rst).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
