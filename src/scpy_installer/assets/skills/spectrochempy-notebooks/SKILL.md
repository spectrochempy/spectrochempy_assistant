---
name: spectrochempy-notebooks
description: Create, adapt or review scientific Jupyter notebooks using the public SpectroChemPy API while preserving coordinates, units and masks. Use for SpectroChemPy data analysis and plotting, not unrelated notebooks.
---

# SpectroChemPy notebooks

Use the workspace's AGENTS.md as the notebook policy. Keep scientific code
centered on `import spectrochempy as scp`; additional imports need an actual
capability gap, rather than habit.

## Clarify presentation choices

Inspect the dataset dimensions, coordinates and labels before proposing a
display. If several views suit the request and the preference is unclear,
ask a short question before implementing or replacing the view. For example,
offer spectral curves with date labels in a legend, curves colored by a time
coordinate with a colorbar, or both when useful. Neither date labels nor a
colorbar is universally preferable; do not replace one solely because the
other needs fewer lines of code. A technically valid first plot may still
need a presentation choice from the user.

Keep notebook Markdown minimal by default: short headings and essential
assumptions/units. Add detailed steps or discussion only on explicit request.
Reuse answers already given in the conversation. These are preference
questions, not requests to reauthorize already requested work. Continue
independent inspection while waiting, but leave dependent edits pending until
the user chooses.

## Choose calls from the installed API

Check `scp.__version__`, relevant signatures and docstrings before choosing a
reader, treatment or plotting option. Inspect methods on an actual dataset
when necessary: some methods are attached dynamically and class-level lookup
may not expose them. If `**kwargs` hides an option, consult the installed
implementation or matching-version documentation and execute the call.
Do not assume examples from another SCP release apply unchanged.

Use relative path strings for simple inputs. Keep slicing, arithmetic,
reductions and coordinate operations on NDDataset/Coord whenever available.
Check units and masks before combining datasets. A request to view a spectrum
does not imply baseline correction, smoothing, normalization or peak fitting.

## Use native rich inspection

Show an NDDataset or Coord as the final expression of a notebook cell, for
example `brut` after reading. Jupyter then uses SCP's native rich representation
without an extra import or a direct call to a private rendering method.
Prefer this over `print(brut)`, `str(brut)` or a reconstructed metadata report.
For focused coordinate inspection, put `brut.x` or `brut.y` in their own cell
when needed. Add text only for information the native display does not make
clear, such as the installed SCP version or a scientific interpretation.
After execution, check that dataset inspection produced a nonempty
`text/html` output, not merely a plain-text summary.

## Plot and export through SCP

Prefer `dataset.plot()` for one dataset, including a 2D series of spectra,
when it provides the representation selected with the user.
Inspect the series coordinate and its labels before selecting how to identify
curves: the reader may already provide timestamps or other meaningful values.
Keep the series together when native plotting supports the selected view.
If the user chooses a temporal colorbar, use a continuous palette mapped to
the meaningful numeric series coordinate. If the user chooses a legend,
prefer meaningful date or condition labels to arbitrary spectrum numbers.
Use
`scp.plot_multiple(..., labels=[...], legend="best")` to compare distinct
datasets, such as raw and processed data. Use SCP's
plot arguments for size, titles, axis labels, direction and export when the
installed version supports them. Assign unused plotting returns to `_`.
Use `scp.show()` if an explicit display call is needed.

Pass complex NMR spectra directly to methods that support complex input.
For standard 1D plots, `dataset.plot()` and `scp.plot_multiple()` display
the real component by default. Use `.real` explicitly when an operation
requires a real-valued dataset.

For the SpectroChemPy 1.5 workflow, a 2D dataset's default `plot()` method displays
spectral lines. `palette="viridis", colorbar=True` maps colors to its numeric
series coordinate. Plot arguments include `figsize`, `title`, `xlabel`,
`ylabel`, `reverse` and `output`. For distinct datasets, `scp.plot_multiple`
supports `method="pen"`, `figsize`, `output` and `show`.
Verify support again when the installed version changes.

For example, after checking dimensions (y, x), absorbance units, and a numeric
series coordinate suitable for color mapping, and resolving the user's
display preference in favor of a colorbar:

```python
import spectrochempy as scp

brut = scp.read_spg("data/mesure.SPG")
_ = brut.plot(
    palette="viridis",
    colorbar=True,
    figsize=(12, 6),
    title="Spectres IR bruts",
    xlabel="Nombre d’onde (cm⁻¹)",
    ylabel="Absorbance (u. a.)",
    reverse=True,
    output="Spectres_IR.png",
)
```

When absolute timestamps make the colorbar hard to read, an optional display
copy can express elapsed time using Coord arithmetic, without array extraction:

```python
affichage = brut.copy()
affichage.y = (brut.y - brut.y[0]).to("min")
affichage.y.title = "Temps depuis le premier horodatage"
```

Use this only after checking that y is a timestamp coordinate in time units,
that the intended origin is the first imported timestamp and that ordering is
appropriate. Preserve the original coordinate and datetime labels in `brut`.
Do not interpret elapsed timestamps as reaction time without experimental
evidence. In SPG files, the native timestamps exposed by the reader need not
describe the same event as dates embedded in spectrum titles.

Adapt the reader, units, labels and language to the actual data. Do not label
transmittance or unclassified intensity as absorbance. Spectrum numbers only
identify the imported dataset order; do not infer experimental conditions from them. For large
series, choose an appropriate display rather than an unreadable legend.

## Explain and verify

Separate the purpose, import/inspection and display/treatment into readable
cells as needed. Keep Markdown minimal by default; use detailed explanations only on explicit request. In concise mode,
use short headings and only essential context; do not narrate every API call,
plot argument, import decision or verification step. In detailed mode, explain
the workflow and scientific choices more fully. In both modes, preserve units,
essential scientific assumptions and limitations that affect interpretation;
keep reproducibility parameters explicit in the code. For processing, preserve
raw data, work on a copy and compare results. For display alone, retain the raw
dataset and briefly indicate that no treatment was applied when needed to
avoid ambiguity. Keep operational verification details in the final report
rather than expanding notebook Markdown unless the user requests them.

The current request defines the scope: an API/explanation question about an
existing notebook requires an answer, not notebook edits, execution, dataset
selection or a new validation cycle. Active guides do not reactivate finished work.

Create and edit `.ipynb` content exclusively through the available Jupyter MCP
tools. Never fall back to generic notebook-file writes. Run cells, inspect
outputs and errors, and visually inspect the plot when constructing or changing
the notebook. Before claiming fresh-kernel reproducibility, verify a complete run
in a separate validation kernel when requested. Never restart or shut down the
active working kernel just to complete a guide. Ask before clearing it unless the
current request explicitly authorizes that restart. If separate validation is
unavailable, state that it was not performed. Save via Jupyter.

For notebook construction or edits, run the read-only local check:

```sh
python skills/spectrochempy-notebooks/scripts/check_notebook.py Affichage_IR.ipynb --strict
```

The checker flags selected imports, `.data` access, syntax errors, unexecuted
cells and stored execution errors. Warnings require review, not automatic
rejection: explain any necessary exception in the notebook. Without `--strict`,
only syntax errors and stored execution errors cause a nonzero exit status.
This check does not validate scientific choices or prove freshness of outputs.

## Keep examples readable and respect scientific intent

Place executable code before its associated output. Keep a short example focused
on one workflow; offer a linked guide or optional section for longer explanation
instead of expanding every example. Preserve the detail preference already given
by the user. Do not replace meaningful rich output with a screenshot or a long
printed dump. Inspect installed model/result objects for native rich summaries
of parameters, peaks, metrics or validation when those are useful. A focused
result view is often clearer than repeating a complete report.

Target SpectroChemPy 1.5, while checking the actual version and capabilities
of the selected release or development build. Inspect the actual public API before choosing an
attribute; do not assume singular/plural spellings such as result/results. If
no suitable rich view exists, state the gap and show a small explicit fallback,
rather than modifying SCP or inventing a renderer in the notebook.

When editing someone else's notebook, separate presentation improvements from
changes to its scientific model, numerical choices or conclusions. Correct
provable errors with evidence and explain their effect. For an uncertain
interpretation or methodological change, describe the issue and ask the user
to decide before applying it. Preserve the original notebook or an agreed copy.
Do not treat an unresolved documentation discussion as a validated scientific rule.

## Warnings, preferences and units

Inspect the cause of a warning before deciding how it should appear. Fix a
verified API misuse when that preserves the intended science. Never use blanket
warning suppression to produce a clean-looking notebook. An optional local
filter must target only an understood repetitive message; keep an explanation
of the underlying issue, for example irregular timestamps. Do not alter measured
coordinates or values merely to eliminate the message.

Use per-plot options where possible. Do not reset the user's preferences, write
global styles or persist a plotting configuration without an explicit request.
Test unavoidable persistent-setting examples in an isolated configuration.
Use verified public SCP helpers for path handling, figure lifecycle and temporary
outputs when supported by the installed version. Relative strings remain best
for simple file paths. A helper's existence does not prove that it performs the
needed operation: execute the relevant call before relying on it. If a helper
is absent or ineffective, report the gap and make any minimal external fallback
explicit. Do not assume a proposed API such as a temporary-directory context
has been released.

Distinguish a numeric conversion between compatible units from assigning a unit
to correct proven import metadata. Forced assignment requires independent
knowledge of the actual unit, explicit explanation and preservation of the raw
object. Check that normalisation and other transforms leave physically honest
labels; a retained unit attribute alone does not establish dimensional validity.

## References and predictive validation

For methodological statements that need a citation, verify the scientific source
and cite it rather than inventing a DOI, author list or benchmark. Reuse an
available project bibliography; do not assume the installer contains the source
repository's bibliography or publication data. When adapting a reference example,
identify substantive changes to data selection, preprocessing or model choices.

For supervised prediction, split training and evaluation data before fitting
preprocessing, and refit preprocessing within each cross-validation training
fold. Report the split/fold procedure, randomness when applicable and metric
meaning. Do not describe a training score as independent evaluation. Separate
solver success from scientific adequacy; missing uncertainty is not zero
uncertainty. Keep essential qualifications visible without repeating generic
warnings after every result.

Jupyter normally displays figures inline. Add scp.show() to a separately exported
plain Python script only if needed for that execution context, rather than adding
redundant display instructions to every notebook cell.

Do not increase iteration budgets, retune constraints, clip negative values or
add an arbitrary offset merely to force convergence or silence a diagnostic.
Keep non-convergence and its consequences visible. Such changes require a
scientific justification and agreement when they alter the established protocol.

## Active guides and live datasets

Before continuing, retrieve the active study context with the available MCP tool.
Use its selected data and enabled/edited steps. Inspect the live kernel and the
notebook before loading: reuse a matching raw FID already present, preserve it,
and process that object into a separate spectrum. Verify source and import
options, not only the variable name. After a kernel restart inspect again; after
a processing change recompute affected results from unchanged raw data. Keep
notebook Markdown minimal unless the user explicitly requests more explanation.
