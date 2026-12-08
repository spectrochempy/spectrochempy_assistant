project = "SpectroChemPy Assistant"
author = "SpectroChemPy developers"
release = "0.1.0.dev0"
extensions = ["myst_parser"]
html_theme = "pydata_sphinx_theme"
html_title = "SpectroChemPy Assistant"
html_static_path = ["_static"]
html_logo = "_static/scpy.png"
html_theme_options = {
    "navigation_depth": 2,
    "external_links": [{"name": "SpectroChemPy documentation", "url": "https://www.spectrochempy.fr/"}],
}
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]
source_suffix = {".md": "markdown"}
myst_heading_anchors = 3
