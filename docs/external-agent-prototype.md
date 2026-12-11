# Open in an agent

Local prototype for the **Open in an agent…** action. Run the launcher from a
terminal with the study workspace path and the study's relative folder name.
Use a Python environment containing Jupyter Server and the MCP SDK (`mcp`).

```sh
python scripts/open_study_agent.py --workspace /path/to/installation/workspace \
  --study studies/example-ftir-study --preview
python scripts/open_study_agent.py --workspace /path/to/installation/workspace \
  --study studies/example-ftir-study
```

The preview shows the saved context. The launcher offers the compatible CLI
executables it finds in the workspace or on PATH, or opens the single available
one. Add `--agent codex` or `--agent claude` to choose explicitly. Sign-in is
handled by the selected agent. The launcher adds its MCP connection for this
invocation and starts at the study folder without entering an initial prompt.

Ask the agent to call `get_study_context` before using the study. It gets the
notebook and notes paths relative to the workspace root, the last saved source
selection and enabled steps. The server is a local stdio child scoped to the
study chosen at launch. Opening a different study in JupyterLab does not retarget
the terminal. The agent's shell permissions remain governed by the agent client.

The prototype reads saved context. Live kernel inspection and notebook editing
through MCP require a separate connection to the intended notebook. A terminal launcher is available for development alongside the Desktop entry point.

## Desktop entry point

From Desktop Home, select **Open in an agent…** on the study card. Desktop
uses the workspace's installed Codex or Claude Code connector. If both are
available, it asks which one to open. If neither is available, install a
connector from the AI settings. The selected agent handles its own sign-in.
The native Desktop controller provides MCP over stdio directly to that agent.
