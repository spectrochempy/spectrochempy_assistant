# VS Code: a possible next client

A basic VS Code path can reuse the existing study folders, notebooks, metadata-named study notes,
data links, environment record and guide Markdown. VS Code's Python and Jupyter
extensions already support notebooks and selection of an existing Python kernel.
A first adaptation could generate a .code-workspace file and instructions to
select the private scientific Python, without creating a second scientific engine.
This is a proposal, not an implemented or tested integration.

A native Assistant sidebar is a larger step. The current panel depends on
JupyterLab's document manager, rendering and commands; its JavaScript cannot be
installed unchanged as a VS Code extension. A VS Code adapter would need its own
views/commands, guide editing and copy actions, study selection, kernel discovery
and explicit save/restart behavior. The Python study engine and guide catalogue
should remain shared. AI integration would also depend on the chosen VS Code
agent rather than automatically reusing the JupyterLab chat UI.

The recommended first milestone is opening an existing study, choosing the same
kernel and executing a notebook; add a dedicated sidebar only after validating
that workflow. No time estimate is claimed before that prototype is tested.

References: [Jupyter notebooks](https://code.visualstudio.com/docs/datascience/jupyter-notebooks),
[kernel selection](https://code.visualstudio.com/docs/datascience/jupyter-kernel-management).
