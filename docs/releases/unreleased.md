# Unreleased

See [0.2.0-alpha.1](spectrochempy_assistant-v0.2.0-alpha.1.md) for the latest preview.

- The scientific MCP Gateway can delegate to Ollama on the same machine or
  at an explicitly approved private-network endpoint.
  [PR #64](https://github.com/spectrochempy/spectrochempy_assistant/pull/64)

- The scientific MCP client now waits up to 90 seconds for its local launcher.
  Adjust this wait with `--mcp-startup-timeout` on slower machines.
