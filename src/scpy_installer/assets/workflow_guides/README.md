# SpectroChemPy workflow catalogue

Open [the catalogue](INDEX.md), choose a guide, and use its ready-to-use agent
request. The three collections cover general spectroscopy, NMR, and IRIS.
English is the default; users may request another conversation or document
language without needing a separate copy of every guide.

This standalone content package is intended for the configurator, JupyterLab,
and a future VS Code integration. It changes no installation and adds no MCP
server. It is not yet integrated into the interface.

## Delivery status

Guides were prepared against local sources identified by revision and SHA256.
Structural and provenance checks are recorded in `VALIDATION.json`.
The workflows were not executed as part of this delivery. Web references
have their own check status: a verified local source does not prove that a
deployed page is available. Qualifying variants on a particular environment
is separate from preparing these guides.

## Interface integration

`catalog.json` is the editable content source. `guides/*.md` and `INDEX.md`
are generated. The versioned schema gives each guide a stable ID, collection,
prerequisites, questions, conditional variants, steps, checks, an agent
request, and references.

Show general workflows first. For NMR and IRIS, check the distribution and
the listed public `capabilities` using the workspace Python. These symbols
are capability criteria, not arbitrary JSON code to evaluate. Their presence
does not qualify every instrument profile. Check additional variant-specific
capabilities before offering that branch. If a plugin is missing or fails to
load, explain the prerequisite. Recheck after environment changes; do not
install packages automatically.

`latest` URLs are reading links, not compatibility guarantees. Use versioned
documentation matching the installation where available; retain pinned source
links for provenance. No universal package-version-to-documentation-URL mapping
is assumed.

Start integration with listing guides, opening a guide, and copying its
request. Generation and execution stay with the agent and workspace tools.
Do not add another scientific computation engine to the panel.

## Editing and checks

Edit `catalog.json`, then regenerate and check with Python:

```sh
python tools/render_catalog.py
python tools/validate_catalog.py
```

The default check verifies package consistency. To verify source fingerprints
as well:

```sh
python tools/validate_catalog.py --core-root /path/to/core-checkout --nmr-root /path/to/nmr-checkout
```

`SOURCE_MANIFEST.json` contains repository-relative paths, revisions, and
fingerprints, not scientific data. Each repository remains the authority for
its code and licence. Examples and datasets are not redistributed here.
