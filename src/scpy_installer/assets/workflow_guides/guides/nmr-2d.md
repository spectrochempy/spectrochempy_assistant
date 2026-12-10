# Process and explore a 2D NMR acquisition

Transform a qualified acquisition and inspect its components.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- The spectrochempy-nmr plugin must be installed, loadable, and expose the required API in this kernel.
- A complete experiment folder with acquisition metadata; keep parameter files alongside fid/ser.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- What quadrature mode is established by acquisition metadata?
- Are increments complete and uniformly sampled?
- Is the goal a locating map or phased absorption?

## Variants

- **Magnitude display** — Locate peaks without interpreting signed areas.
- **Phased RR plane** — Phase and component conventions are established.
- **TopSpin replay** — A supported replay profile and compatible parameters are available.

## Steps

1. Inspect components, time axes, and sampling.
2. Verify quadrature without inferring it from the experiment name.
3. Apply documented processing to the appropriate acquired axes.
4. Inspect the map, sections, signs, and axis referencing.

## Checks and limitations

- Do not apply a complete F1 transform to unreconstructed NUS or unknown quadrature.
- Ordinary transforms may produce Hz offsets without establishing a ppm reference.
- Access RR/RI/IR/II through the public facade.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me process this 2D NMR acquisition after checking quadrature, sampling, and components. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [processing 2d](https://www.spectrochempy.fr/projects/nmr/latest/userguide/processing_2d.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/processing_2d.py).
  Deployed page not checked during preparation.
- [components 2d](https://www.spectrochempy.fr/projects/nmr/latest/userguide/components_2d.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/components_2d.py).
  Deployed page not checked during preparation.
- [replay 2d](https://www.spectrochempy.fr/projects/nmr/latest/userguide/replay_2d.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy_nmr/blob/6bc9905abcc23c5a794b86e9f007599b0c6f624e/docs/userguide/replay_2d.py).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
