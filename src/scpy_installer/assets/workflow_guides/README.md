# SpectroChemPy workflow catalogue

Open [the catalogue](INDEX.md), choose a guide, and use its ready-to-use agent
request. The collections cover general spectroscopy, NMR, and IRIS. English
is the default; users may request another conversation or document language.

This directory is the single maintained editorial source in the Assistant
repository. It is also packaged directly for the configurator and JupyterLab
panel, with no external catalogue to synchronize.

## Editing and generation

Edit `catalog.json` for individual guide content and `COMMON.md` for shared
scientific guidance. `guides/*.md` and `INDEX.md` are generated views and must
not be edited independently. From the repository root, run:

```sh
python scripts/render_guides.py
python scripts/validate_guides.py
```

When removing a catalogue entry, remove its obsolete generated Markdown file
as well. The validator rejects stale, missing, or extra generated files. CI
checks that the committed views match the catalogue before packaging.
The [contribution guide](../../../../CONTRIBUTING.md#workflow-guide-sources)
describes the workflow. Existing study adaptations remain independent and are
never overwritten by a reference update.

## Provenance and scientific status

`SOURCE_MANIFEST.json` records scientific documentation paths, pinned revisions,
and SHA256 fingerprints. `VALIDATION.json` preserves the original preparation
checks; it is historical evidence, not proof that later edits were tested.
For current structural checks, run the validator above. Optional provenance
checks use the recorded Git revisions rather than the current working files:

```sh
python scripts/validate_guides.py --core-root /path/to/core-checkout --nmr-root /path/to/nmr-checkout
```

The workflows are source-checked, not scientifically qualified by these tools.
Execution in a fresh kernel and real-data verification remain separate steps.
Web references retain their own check status. A verified source does not prove
that a deployed page is available. The `latest` pages evolve; compare their API
with the installed version and use matching versioned documentation if available.

## Consumers

`catalog.json` has stable guide IDs, prerequisites, questions, conditional
variants, steps, checks, agent requests, and references. Consumers must check
plugin distribution and public API capabilities in the actual workspace Python.
A detected symbol does not qualify every acquisition profile. Missing plugins
may be explained and managed explicitly, never installed implicitly.

The panel lists the guides, opens read-only references, copies requests, and
creates editable study adaptations. Scientific computation remains in
SpectroChemPy and its plugins. No new MCP server or second computation engine
is introduced by this catalogue. Original examples and datasets remain in
their source repositories and are not redistributed here.
