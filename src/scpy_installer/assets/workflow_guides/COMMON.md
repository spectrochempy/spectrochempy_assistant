# Shared workflow guidance

These guides support a scientific analysis and complement the documentation.
They do not choose a scientific method on the user's behalf.

Active guides are reference context. The current user message defines what to do.
An explanation or API question after notebook construction does not request a new
analysis, a dataset selection, a full rerun or a fresh-kernel check. Answer that
question directly; resume scientific operations only when requested.

## Choose a workflow

Clarify the scientific question, input file or acquisition folder, known
experimental conditions, and requested output. English is the default for
this catalogue, interface labels, and generated documents. Follow another
language when the user requests it, and preserve their preferred explanation
level when explicitly requested. Otherwise keep notebook Markdown minimal: short
headings and essential assumptions/units only. Put detailed construction context
in study notes rather than long notebook explanations. A notebook is the default output; offer a Python script on request and
verify it in a fresh process.

Before computing, record Python, SpectroChemPy, and required plugin versions
from the actual selected kernel. Check the public API capabilities. An
installed distribution does not prove that the plugin loads or supports the
acquisition. If a prerequisite is missing, explain it and offer the plugin
manager; do not install anything implicitly.

The guides were prepared against sources listed in the manifest. The
`source_checked` status means source preparation, not notebook execution or
scientific validation on the user's data. Do not display it as a "validated"
badge. Every unqualified variant still needs verification.

A new study notebook starts with a title and SpectroChemPy import only. Build
reading cells for the selected source, reusing or updating existing cells rather
than appending duplicate reads. Prefer paths relative to the notebook, including
`data/` links to external originals. Keep machine configuration JSON internal;
notebook code does not need a JSON setup cell.

## Preserve and inspect

Use the public API with `import spectrochempy as scp`. Preserve raw data and
work on a copy or a new object. Inspect dimensions, coordinates, units, masks,
and metadata before choosing an axis. Avoid `.data` extraction or conversions
that discard this information. Do not invent an experimental variable from
spectrum indices.

Define regions in physical coordinates and check the selected points,
particularly on descending axes. Do not smooth, normalize, subtract a
baseline, or convert units without a reason. Compare before and after and
keep interpretation-sensitive parameters explicit. Example settings are not
universal defaults.

## Produce and verify

Create and edit notebooks through the available Jupyter MCP tools, following
the workspace AGENTS.md. If these tools are unavailable, provide the plan and
explain what prevented execution. Use short cells, place code before its
output, prefer useful native rich summaries, and inspect plots.

Use reproducible paths from the document's final location. When constructing or
changing a notebook, run the affected cells, inspect errors and warnings, and save
through Jupyter. A full fresh-kernel run is needed before claiming fresh-kernel
reproducibility; prefer a separate validation kernel when this check is requested.
Never restart or shut down the working kernel merely to complete a guide. Ask
before clearing it unless the current request explicitly authorizes that restart.
If the separate check is unavailable, state that it was not performed. Keep
operational validation details in study notes rather than adding test cells.

Record chosen parameters, assumptions, versions, useful results, and limits
in the document and summarize them in STUDY.md when working in a study.
Do not overwrite existing results without agreement. Distinguish a fixture
demonstration, adaptation to the user's data, and an authenticated agent
trial. Never silently retune parameters to force convergence or an expected
figure.

## Continue across complementary guides

Active guides describe successive goals, not separate notebooks to regenerate.
Use the selected file and dataset variable from the live study context. Inspect
the notebook and kernel first; confirm source, raw/processed domain, coordinates
and import options before reusing a dataset. Keep raw FIDs unchanged. A kernel
restart invalidates remembered object identities. Saved outputs do not prove an
object is loaded. Changes to processing parameters invalidate downstream outputs,
not an unchanged raw import. Edit the existing processing cells and recompute from
raw; do not accumulate another import or process the processed spectrum again.
Editable steps are proposed instructions, not proof that a step ran.
