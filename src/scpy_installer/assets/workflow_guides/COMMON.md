# Shared workflow guidance

These guides support a scientific analysis and complement the documentation.
They do not choose a scientific method on the user's behalf.

## Choose a workflow

Clarify the scientific question, input file or acquisition folder, known
experimental conditions, and requested output. English is the default for
this catalogue, interface labels, and generated documents. Follow another
language when the user requests it, and preserve their preferred explanation
level. A notebook is the default output; offer a Python script on request and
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

Use reproducible paths from the document's final location. Run the entire
notebook in a fresh kernel, inspect errors and warnings, and save through
Jupyter. For a script, use the workspace Python in the intended working
directory. Run the workspace notebook checker if available; this does not
validate scientific choices or, by itself, prove fresh outputs.

Record chosen parameters, assumptions, versions, useful results, and limits
in the document and summarize them in STUDY.md when working in a study.
Do not overwrite existing results without agreement. Distinguish a fixture
demonstration, adaptation to the user's data, and an authenticated agent
trial. Never silently retune parameters to force convergence or an expected
figure.
