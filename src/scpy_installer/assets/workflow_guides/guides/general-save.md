# Save and resume an analysis

Preserve scientific objects and an executable document.

Status: prepared against sources; workspace execution still needs verification.

## Before starting

- Use the selected kernel’s Python and SpectroChemPy; read the shared guidance.
- Spectral data with identified coordinates and units.

Also read [the shared guidance](../COMMON.md).

## Questions to clarify

- Which results and metadata must be retained?
- What sharing format is needed?
- Does the recipient have the required plugins?

## Variants

- **Native SCP** — Retain information supported by native serialization.
- **Data export** — Check which information the target format loses.
- **Notebook or script** — Document environment, paths, and external inputs.

## Steps

1. Choose output names without overwriting originals.
2. Save results and the document.
3. Reload a result in a fresh context.
4. Verify useful coordinates, units, and values after reloading.

## Checks and limitations

- Tabular export may lose masks and metadata.
- Saving a file does not establish workflow reproducibility.
- Identify external inputs without implicitly embedding private data.

## Ready-to-use agent request

```text
Read AGENTS.md and the catalogue’s shared guidance. Help me save this analysis and verify that it can be resumed in a fresh context. Use English unless I request another language, and keep notebook Markdown minimal unless I explicitly request more explanation. Before processing, check versions, capabilities, and metadata; ask the missing questions in this guide. Present relevant variants without silently choosing scientific parameters. Preserve raw data. When I request notebook construction or a scientific change, edit through Jupyter MCP, run the affected cells, inspect outputs, and save. For a requested reproducibility check, prefer a separate validation kernel; never restart the active working kernel without explicit authorization. For an API or explanation question, answer it without rerunning this guide. If I request a script, verify it with the workspace Python instead. Link the documentation used and summarize choices in STUDY.md when present. Explicitly identify any step that was not executed. Inspect existing notebook cells and live kernel objects first; reuse verified prerequisites rather than repeating earlier steps.
```

## Documentation and examples

- [export](https://www.spectrochempy.fr/latest/userguide/importexport/export.html) — guide and source example.
  [Pinned source](https://github.com/spectrochempy/spectrochempy/blob/0b8b156d1ab8d61aea11bb80301055c9b4eea4fb/docs/sources/userguide/importexport/export.py).
  Deployed page not checked during preparation.

The `latest` pages evolve. Compare their API with the installed version;
pinned sources preserve provenance without guaranteeing compatibility.
