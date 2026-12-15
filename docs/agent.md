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

The client gives the local MCP launcher 90 seconds to initialize. On a
machine that starts it more slowly, pass `--mcp-startup-timeout` (1 to 300
seconds) to `doctor`, `chat`, `mcp approve`, or `mcp serve`.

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

The release's `spectrochempy_assistant_lab` wheel supplies
`spectrochempy-assistant-project`. Install that wheel with the
[Lab MCP extra](extension.md#study-context-and-local-mcp) in the project
environment and enable MCP there. Install the full Assistant package with
`[agent]` as shown above to get `spectrochempy-agent`. You can install both
packages in one Python environment or keep the client and project in separate
environments.

For live mode, open the project's workspace in JupyterLab. Add `--saved-only`
to connect without JupyterLab.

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

## Read-only scientific chat in the terminal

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

## Delegate a question from Codex

The optional stdio Gateway exposes one tool, `delegate_analysis(question)`.
Use it to request a scientific review or a proposed workflow step for an
approved study. Codex can then review the result and decide which changes
or checks to carry out. The same read-only study policy as `chat` applies.

From a local terminal, review the saved workflow and the text you want to share.
Approve the Gateway profile by entering `SEND` when prompted. This step uses
the local MCP connection and creates a consent file. It uses no API credits.

```sh
spectrochempy-agent mcp approve --project /absolute/path/to/project --saved-only \
  --project-launcher /absolute/path/to/spectrochempy-assistant-project \
  --study-id "$STUDY_ID" --provider openai --model "$OPENAI_MODEL" --allow-api \
  --consent-file /absolute/private/path/pca-gateway.approval
```

Keep the consent file in your own private directory. For an open Desktop
workspace, use `--mcp-config` with its local JSON export in place of the project
options. For a live independent project, omit `--saved-only` and keep JupyterLab
running. Add `--notes` to include notes or `--live` to include approved live
cell source, including unsaved edits. Match all these options in the server
configuration.

Supply the provider key in the local environment and forward only its variable
name in the Codex configuration. Use the same values for the launcher, study
ID, model, approval file and limits as in the approval command. On Windows,
use the absolute paths to the `.exe` launchers.

```toml
[mcp_servers.spectrochempy_gateway]
command = "/absolute/path/to/spectrochempy-agent"
args = [
  "mcp", "serve", "--project", "/absolute/path/to/project", "--saved-only",
  "--project-launcher", "/absolute/path/to/spectrochempy-assistant-project",
  "--study-id", "<exact-study-id>", "--provider", "openai", "--model", "<approved-model>",
  "--allow-api", "--consent-file", "/absolute/private/path/pca-gateway.approval",
]
env_vars = ["OPENAI_API_KEY"]
enabled_tools = ["delegate_analysis"]
startup_timeout_sec = 225
tool_timeout_sec = 225
```

For Mistral, use `--provider mistral`, its approved model name and
`MISTRAL_API_KEY` in the matching commands and configuration. Configure any
direct Assistant MCP server under its own name. [Codex MCP configuration](https://learn.chatgpt.com/docs/extend/mcp?surface=cli#configure-with-configtoml)

### Run the Gateway with Ollama

Start Ollama with cloud features disabled and choose an installed local model
that supports tool calls. For a small synthetic PCA review, `qwen3:1.7b` worked
with an explicit instruction to call the study-context tool once with an empty
object, then cite the returned steps.

Use `--provider ollama --model qwen3:1.7b` with `mcp approve` and `mcp serve`.
The default endpoint is `http://127.0.0.1:11434/v1`. To use another machine,
pass its private IP and port with `--ollama-url`, for example
`http://192.168.1.28:11489/v1`. Review the destination printed by `mcp approve`
and enter `SEND`. The consent is bound to the endpoint and authentication mode.
Keep `--allow-api` to acknowledge the separate transfer confirmation.

For private servers that require a bearer token, supply a credential dedicated
to that server in `OLLAMA_API_KEY` and add `--ollama-auth` to both commands.
Forward `OLLAMA_API_KEY` in the Codex `env_vars` list only for that mode. With
authentication, use HTTPS on the LAN or an SSH tunnel to a loopback endpoint.
An unauthenticated HTTP endpoint sends the approved text in cleartext on the LAN.

If macOS reports a connection failure while `curl` reaches the same server,
check **System Settings → Privacy & Security → Local Network** for the app
running Codex, then try the Gateway from Terminal. See Apple's
[local-network privacy guidance](https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy).

The Gateway counts requests even if Ollama omits token usage. In that case the
result marks the token count as incomplete. Inference on an Ollama server in
[local-only mode](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features)
uses no OpenAI or Mistral credits.

### Timeouts and results

If you increase `--mcp-startup-timeout` for `mcp serve`, allow enough time
for it within the Gateway's `--timeout` and Codex's `startup_timeout_sec`.
Changing the local MCP startup wait does not require a new approval.

In Codex, try “Use `spectrochempy_gateway` to suggest one verification before
PCA and cite the saved step that supports it.” Send a bounded question and
include only the text you intend to share with the selected provider.

The structured result includes the status, answer, verified citations, a
saved context revision when available, a request ID and usage for the task
and process. Cited notes and live cells include a revision fingerprint in
`source_revisions`. An answer with no verified citation is marked as general guidance.
The Gateway asks the model for a synthesis and checks for reproduced tool
results, complete text excerpts and copied numeric arrays.
It also withholds answers over 8,192 UTF-8 bytes after redaction.
There is one active task per process, with a default timeout of
210 seconds. `--timeout` accepts 1 through 900 seconds. The session defaults
remain 16 API attempts and 64,000 reported tokens. A new process starts new
counters. The returned counters describe reported usage and API attempts.

Changing the approved study or its evidence requires a new approval.
Remove the consent file to revoke the profile and close the MCP server to
cancel work in progress. A client can also cancel an individual MCP request.
Attempts already sent still count against the session budget. For a budget or
credit error, use the manual continuation in a regular Codex session with the
study ID and question, subject to the same study permissions and your sharing
policy. Set `--no-manual-fallback` on both commands to omit the continuation
suggestion. The Gateway sends no automatic replacement request.

Responses identify the evidence read. A suggested analysis still needs scientific
review. The provider adapters were checked against simulated HTTP exchanges.
