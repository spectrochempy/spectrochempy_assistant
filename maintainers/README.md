# Maintainer references

Start with the [Desktop/interface handoff](desktop-handoff.md) for the delivered
baseline, Mac setup, source map, validation limits, remaining tasks and safe
cross-machine task-record coordination. The
[Desktop prerelease notes](../docs/releases/desktop-v0.1.0-alpha.1.md) describe
the actual user download/install path.

This implementation originated in the optional workspace-installer prototype,
prepared against SpectroChemPy core commit
`0b8b156d1ab8d61aea11bb80301055c9b4eea4fb`. It is independent of the legacy
Assistant runtime, preserved in the separate archived repository
`spectrochempy/spectrochempy_assistant_archive`.

The initial import retains the configurator, JupyterLab panel, shared study
engine, bundled guides and tests. Machine-specific migration receipts and early
prototype logs are retained locally and excluded from this repository.
See [the provisional roadmap](../docs/roadmap.md) for active product direction.

Guide content and its rendering/validation tools are maintained here. The
canonical editorial source is
[`catalog.json`](../src/scpy_installer/assets/workflow_guides/catalog.json),
with shared rules in
[`COMMON.md`](../src/scpy_installer/assets/workflow_guides/COMMON.md).
The [contribution guide](../CONTRIBUTING.md#workflow-guide-sources) describes
generation and validation. The former external catalogue is retired; it is not
a second source to synchronize. Scientific documentation remains owned by the
core and plugin repositories recorded in the provenance manifest.
