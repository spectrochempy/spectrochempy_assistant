# Scientific MCP diagnostic

`spectrochempy-agent doctor` checks the local Assistant MCP launcher, lists the
tools it advertises, and verifies that the application or project allows access.
The diagnostic needs no internet connection, AI provider, or API key. The
advertised tools describe the server surface. Permissions and live notebook sharing are
checked separately by Assistant.

From the Assistant checkout, install the optional client in a Python environment:

```sh
python -m pip install '.[agent]'
```

For a local Assistant wheel, append `[agent]` to its path in the install command.

## Assistant Desktop

Export **Other MCP client** from **Settings → External agents**, save the JSON
locally and pass its path explicitly:

```sh
spectrochempy-agent doctor --mcp-config '/path/to/assistant-mcp.json'
```

The command displays the launcher and its arguments for review. Proceed only
with an export you trust. On Windows, open Desktop before running the diagnostic.
On macOS and Linux, connecting can start Desktop, which follows its usual update
preferences. Select a workspace in Desktop and enable external agents first.

## Independent JupyterLab project

Install the [Lab MCP extra](extension.md#study-context-and-local-mcp) in the
project environment and enable MCP there. For live mode, open that project's
workspace in JupyterLab. Add `--saved-only` to connect without JupyterLab.

```sh
spectrochempy-agent doctor --project '/path/to/project' \
  --project-launcher '/path/to/env/bin/spectrochempy-assistant-project' --saved-only
```

`--project-launcher` can be omitted when the installed executable is on `PATH`.
Use the executable's absolute path when the Lab environment differs from the
client's. For unattended checks, `--yes` authorizes the displayed launcher.

Pass `--study-id` with an exact ID obtained from `list_studies` to check a
specific study. In Desktop, this checks the study list without switching the
active notebook. In independent live mode, the diagnostic reports whether the
notebook is uniquely shared, unshared, or shared in multiple views. Use a current
Lab extension for this per-study sharing check. The diagnostic reads neither
notebook cells nor kernel state. Ctrl-C closes the diagnostic and its MCP subprocess.

## Read-only scientific chat

Set `OPENAI_API_KEY` for OpenAI Responses or `MISTRAL_API_KEY` for Mistral in the
agent's environment. Choose a provider and a model that supports function calls.
The provider, model and study are fixed for the session. Use current Assistant
and Lab launchers that advertise `bind_study`.

```sh
spectrochempy-agent chat --project '/path/to/project' --saved-only \
  --provider openai --model "$OPENAI_MODEL" --allow-api
```

Without `--study-id`, the CLI lists studies locally and asks which one to bind.
With `--mcp-config`, open Desktop and select the workspace before connecting.
For `--live` in either mode, already open the study notebook and, in independent
JupyterLab, share it with the local agent.

`--allow-api` enables a separate confirmation. The CLI shows the study,
destination, model, data categories and budgets. Type `SEND` only if you approve
transmission and API usage for that session. `--yes` only approves launching the
local executable. The API key stays in the client process and authenticates
requests to the selected provider. OpenAI Responses requests use `store: false`.

By default the model can request the saved workflow and an alias for the selected
source. `--notes` adds saved study notes. `--live` adds cell source, including
unsaved edits. The model's tools are limited to these categories. The client
bounds their replies, masks known study identifiers and uses heuristics for
common path and credential formats. Review the saved workflow, prompts, notes
and cell source for confidential text before sharing them. A change to the
authorized study revision or loss of access ends the session.

The model can list cell indices and request a cell's source separately. Notes and
cell source use continuation offsets into redacted text. The client omits files
or cells that exceed its local redaction limit.
When notes or live source are enabled, the conversation retains earlier questions
and reads any optional evidence again as needed. This limits the reuse of
material quoted in tool replies or answers to the turn that requested it.

Use `/usage` for API attempts and reported tokens, `/reset` to clear the message
history and `/quit` to end the session. Resetting history preserves session usage.
The defaults are 16 API attempts and 64,000 reported tokens per session, adjustable
with `--request-budget` and `--token-budget`. A turn uses at most eight model
requests, 12 tool calls and 32,000 reported tokens. A response can cross a token
limit before its usage is known. Missing or partial provider usage is identified
in the summary. Credit or quota exhaustion and temporary rate limiting end the
session with distinct messages. No failed request is retried automatically.
If the provider stops at its output limit, the session reports the truncation
and includes any reported usage in the summary. It also reports an interrupted
or filtered response and preserves reported usage for that attempt.

If the session stops, give the study ID and your last question to
[Codex Terminal](guides-ai.md#codex-terminal). Continue in your regular Codex
session with its usual quota. Select which evidence to share when you resume.

Responses identify the evidence read. A suggested analysis still needs scientific
review. The provider adapters were checked against simulated HTTP exchanges.
