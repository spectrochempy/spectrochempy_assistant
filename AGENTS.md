# SpectroChemPy Assistant

Read CONTRIBUTING.md before changing this repository. This is the new optional
configurator, JupyterLab panel and guide catalogue, not the archived application.
The implementation uses SpectroChemPy's public API; core scientific fixes belong
in the core repository. Keep internal `scpy_installer` imports and the
`spectrochempy-setup` compatibility command stable.

Preserve user notebooks, study adaptations, original data and external data
folders. Configuration changes require the explicit save/continue/cancel choice;
never add silent saves or authenticated AI calls to tests. Guide availability is
not evidence of scientific validation. Report actual platforms and versions.

No commits, branches, remote creation, pushes, PRs or publication without explicit
maintainer authorization. Local development and validation may proceed. Do not
run pre-commit during development; read-only targeted lint checks are welcome.
Keep generated frontend assets with their sources and lockfile. Do not edit the
legacy archive or bring its runtime back into this project.

## Interface design

For configurator, JupyterLab panel or future VS Code interface changes, read
[assistant-interface-design](.agents/skills/assistant-interface-design/SKILL.md).
It captures current product decisions, client-specific validation and how to
revise guidance from trial feedback. Scientific notebook authoring uses the
separate bundled spectrochempy-notebooks skill.
