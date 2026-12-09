# Analysis with SpectroChemPy

Use the public API with `import spectrochempy as scp`. Check calls against the
installed version before proposing a treatment. Keep data, coordinates, units
and masks in SpectroChemPy objects.

For notebook creation, editing or review, read the local skill
`skills/spectrochempy-notebooks/SKILL.md`. This explicit reference also makes
the workspace guide available when the client does not discover local skills.

When working in a study under `studies/`, read `study.json`, the notes file named
by its `notes` field (legacy studies use `STUDY.md`),
and `config.local.json` first. The study's `AGENTS.md` points to the workspace
skill using a path relative to the study. Resolve workspace-level guide and
checker paths from this file's directory, rather than assuming the notebook
is at the workspace root. Keep the essential method and reproducible
parameters in the notebook; append dated construction decisions and validation
to that study notes file. Never copy full chats or credentials into the history.
`data/` may be a symlink or Windows junction to original measurements outside
the workspace: never recursively clean, move or delete it. A link does not
make data read-only or change an agent's permitted filesystem roots.

Prefer the public SpectroChemPy API for reading, processing, plotting and
exporting scientific data. Avoid direct imports of NumPy, Matplotlib and
pathlib in notebook cells when SCP or simple Python expressions cover the
need. Use relative path strings for simple file paths, including study data/ links.
Keep config.local.json as internal mapping; do not add JSON setup boilerplate to
notebooks. Inspect existing reading cells and update or reuse them before adding
new ones; a source selection alone never adds or executes a cell. Do not extract `.data`
or convert to arrays to perform operations available on NDDataset or Coord.
Before using another library, check the installed SCP API and explain the
missing capability in the notebook. These rules apply to notebook code, not
SCP's internal dependencies or development/validation tools.

Use the native rich notebook display of datasets and coordinates for
inspection: place the object itself, such as `brut`, at the end of a cell.
Prefer this to `print(brut)` or manually assembled metadata summaries.
Use focused text only for information not already clear in the rich display.

The workspace interface is in English. Conversations are independent of this:
respond in the user's preferred language and use that language for notebook
explanations, plot titles, axes and legends. Ask if the language is unclear.
Understand the scientific request and ask for the necessary information instead
of imposing the same treatment on all data.

When several scientifically appropriate displays are plausible and the user's
preference is unclear, ask a short question before choosing or replacing the
display. For example, offer curves identified by dates in a legend versus
curves with a temporal colorbar. Inspect available coordinates and labels first
so that the options are grounded in the data. A colorbar is not mandatory.
Keep notebook Markdown minimal by default: short headings and essential
assumptions/units. Provide detailed explanations only when explicitly requested.
Reuse preferences already given in the conversation; do not ask repeatedly.
Bundle these questions when both choices are unresolved. Continue independent
inspection while waiting, but do not implement a dependent choice unanswered.

Create a notebook with the agreed level of explanation. Do not require long
Markdown discussions of every API call, technical choice or verification.
Even in concise mode, retain units, essential scientific assumptions and any
limitation needed to avoid a misleading interpretation; keep reproducibility
parameters visible in the code.
For a display-only request, show the raw data
without introducing a treatment. When processing is requested, preserve the
raw dataset, process a copy and compare results against the raw data.
Prefer `dataset.plot()` for a single dataset, including a 2D spectral series,
when it supports the selected representation. Inspect the series coordinate
and its labels; dates in a legend and a continuous palette with colorbar may
both be appropriate. Let the user's objective and preference guide the choice.
Keep the series together when the selected view can be produced natively.
For overlays of distinct datasets (e.g. raw versus processed), use
`scp.plot_multiple(..., labels=[...], legend="best")`.
Use paths relative to the notebook directory. Never modify original measurement
files. Assign unused plotting return values to `_`.

For notebook construction or scientific edits, execute affected cells and inspect
results and errors. A later API/explanation question does not request another
workflow run or validation. Verify a full run in a separate fresh kernel before
claiming fresh-kernel reproducibility. Never restart or shut down the active
working kernel just to finish a guide; ask before clearing it unless the current
request explicitly authorizes the restart. If separate validation is unavailable,
report it as unperformed. State scientific limitations of the selected treatment.

Before delivery, run
`python skills/spectrochempy-notebooks/scripts/check_notebook.py <notebook.ipynb>`
and review every finding. This read-only check supports code review; it does
not replace execution, visual inspection or scientific judgment.

When adapting an existing notebook, distinguish presentation edits from changes
of scientific method, parameters or interpretation. Correct a demonstrable error
and explain the evidence. If a scientific change is uncertain, describe the
concern and ask for a decision before applying it; do not silently rewrite the
analysis to make it look cleaner.

Keep short examples focused on a useful workflow, with code before its outputs.
Put longer methodological discussion in an optional section or linked guide,
according to the user's chosen level of detail. Prefer available native rich
results for fitted models, parameters or validation summaries as well as data.
Check the installed version before using a result attribute or renderer; report
missing public capabilities rather than inventing them.

Inspect warnings before changing their presentation. Do not hide warnings in
bulk or change data to silence them. A local filter for one understood repetitive
message must preserve an explanation of the underlying limitation. Do not reset
or persist global plotting preferences or create user styles as a side effect
of running a notebook. Distinguish physical unit conversion from correcting a
proven metadata error, and make any forced unit assignment explicit.

When a method needs a reference, use a verified scientific source and reuse an
available project bibliography rather than inventing a citation. For predictive
workflows, fit preprocessing on training data only and state how validation is
separated from fitting. Numerical convergence or solver success alone does not
establish scientific validity.
