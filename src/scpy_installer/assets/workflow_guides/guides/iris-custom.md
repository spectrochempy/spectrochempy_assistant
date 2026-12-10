# Prepare a custom IRIS kernel

Define a response law when built-in kernels do not apply.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- The spectrochempy-iris plugin must be installed, loadable, and expose the required API in this kernel.
- A spectral series with a known experimental variable, units, and a verified row-by-row correspondence.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- What equation, units, and assumptions apply?
- What are experimental variable p and distributed parameter q?
- Which analytical limits and synthetic controls are available?

## Variants

- **Relaxation** — The law reflects the sequence and signs, rather than a convenient exponential.
- **Diffusion or other physics** — Establish variables, units, and experimental conditions.
- **Nonmonotonic response** — Explicitly describe that evolution and compatibility with non-negativity.

## Steps

1. Write the physical response and check limiting cases.
2. Verify the installed callable/matrix contract and quadrature weighting.
3. Check matrix shape on a small grid.
4. Test a known synthetic case before real data, then inspect reconstruction and residuals.

## Checks and limitations

- Avoid applying quadrature weights twice.
- Do not treat T1/T2 as built-in kernels without checking the API.
- This advanced workflow needs specific qualification; a converged inversion does not validate the response law.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me specify a custom IRIS kernel with units, limiting-case checks, and a synthetic example before analyzing my data. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [iris](https://www.spectrochempy.fr/latest/userguide/analysis/iris.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/analysis/iris.py).

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
