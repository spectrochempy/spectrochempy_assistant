# Measure a PFG diffusion coefficient

Fit resonance attenuation under diffusion weighting.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- The spectrochempy-nmr plugin must be installed, loadable, and expose the required API in this kernel.
- A complete experiment folder with acquisition metadata; keep parameter files alongside fid/ser.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Which sequence, gradients, and timing parameters are available?
- Are b-values established?
- Which isolated resonance and attenuation model are appropriate?

## Variants

- **Supported Bruker diffSte** — Keep diff.xml and acquisition parameters with the full dataset.
- **Prepared series** — Only when the installed version supports that input and explicit b-values.
- **Multiple bands** — Compare apparent estimates under the same conventions.

## Steps

1. Open a compatible series through scp.nmr.Diffusion.
2. Inspect common processing, phase, and scales.
3. Define the region and fit its attenuation.
4. Inspect b-values, D, fitted curve, and residual.

## Checks and limitations

- Do not reconstruct b-values from gradient indices alone.
- Check D units and sequence conventions.
- A single apparent D does not separate overlapping components.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me estimate a PFG diffusion coefficient for a selected band and inspect residuals before interpreting it. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [diffusion pfg](https://www.spectrochempy.fr/projects/nmr/latest/userguide/diffusion_pfg.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/diffusion_pfg.py).
  Deployed page not checked during preparation.
- [diffusion details](https://www.spectrochempy.fr/projects/nmr/latest/userguide/diffusion_details.html) — guide or reference.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/diffusion_details.rst).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
