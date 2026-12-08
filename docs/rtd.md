# Connect to the main Read the Docs documentation

This repository is prepared for an independent Sphinx build with the same
PyData theme family as the main documentation. Its .readthedocs.yaml installs
only the docs extra; it does not download the scientific workspace, run AI or
execute scientific notebooks during a documentation build.

## Local preview now

```sh
python -m pip install ".[docs]"
python -m sphinx -W --keep-going -b html docs docs/_build/html
python -m http.server --directory docs/_build/html 8000
```

Open http://localhost:8000. Internal links are relative; the site can be hosted
below a subproject prefix. The main documentation link points to the existing
SpectroChemPy site. No future Assistant production URL is assumed in the build.

## Publication later

After maintainer approval and repository publication:

1. Import the new Assistant repository into RTD as its own project and use the
   root .readthedocs.yaml configuration. The archived legacy repository must not
   be used as the new source.
2. Build a preview and check navigation, images, search and download links.
3. Add it as a subproject of the main SpectroChemPy RTD project, using an
   approved alias such as assistant. RTD subprojects can be served at
   `/projects/assistant/en/latest/` under the parent's domain. Confirm the
   actual project/domain/language/version prefix in RTD before linking it.
4. Add the verified URL to the main documentation's navigation or Assistant
   introduction, and add a reciprocal link here. The exact host and version
   policy are maintainer decisions, not created automatically by this repo.
5. Keep Assistant versions separate from scientific core versions. A future
   core 1.5 guide must still describe the actual installed core and plugins.

This keeps user-facing pages next to the software they describe without copying
scientific API documentation. RTD subprojects do not automatically unify all
navigation or search; test the resulting site before calling the federation
complete. No production RTD setting, DNS, main-doc navigation or GitHub hook has
been changed by this local delivery.

Reference: [RTD subprojects](https://docs.readthedocs.com/platform/latest/subprojects.html).
