# Experimental versions

These versions are prototypes for evaluation, with no stable-interface promise.
Drafts are visible only to repository collaborators with the required access.

## Desktop preview

[Desktop 0.1.0-alpha.1](desktop-v0.1.0-alpha.1.md) provides native `.deb`, NSIS
`.exe` and Apple Silicon `.dmg` assets under a separate `desktop-` tag. The
repository stays private; this is distinct from the older configurator draft.

## Unreleased

Study navigation alignment: [PR #7](https://github.com/spectrochempy/spectrochempy_assistant/pull/7).

- Keep a visible study chat aligned with study selection and active notebooks;
  selecting a chat reveals its matching notebook. Preserve each conversation and
  unsent draft, respect collapsed/unrelated sidebars, and ignore late openings
  after the user changes study or sidebar. Restore the Assistant panel by name.

MCP connection repair: [PR #6](https://github.com/spectrochempy/spectrochempy_assistant/pull/6).

- Discover the actual local Jupyter MCP port for each server process while
  retaining native chat/persona/browser routing. Preserve explicit AI settings
  and later command-line overrides; update managed configurations with a backup.
  The CI also exercises these contracts with the optional AI profile.

Study chats and managed restarts: [PR #5](https://github.com/spectrochempy/spectrochempy_assistant/pull/5).

- View/copy a local JupyterLab connection link on demand; use the plain address
  when a password is configured. Tokens stay out of progress logs.

- Confirm browser detachment before configuration restarts, then restore the
  same tabs and unsent chat drafts without replaying messages. Upgrading an
  older save bridge requires one manual shutdown first.

- Study chats open beside their notebook in the sidebar. The general chat is
  hidden at startup, with manual access preserved.
- Remember the last selected AI connector for later chats and reloads. The small
  local-model experiment has been withdrawn.

- Open a persistent native conversation for each study and copy its context
  without sending an automatic message. Existing conversations remain intact.

Study workflow improvements: [PR #4](https://github.com/spectrochempy/spectrochempy_assistant/pull/4).

- Choose recognized studies in the configurator instead of browsing arbitrary
  folders; select a study in JupyterLab to open or reveal its notebook.
- Browse server-side data folders from the study form without copying data.
- Name new study documents after their folder (`nmr2.ipynb`, `nmr2-study.md`),
  while continuing to open legacy `analysis.ipynb` and `STUDY.md` studies.

## Version history

```{toctree}
:maxdepth: 1

v0.1.0-alpha.1
desktop-v0.1.0-alpha.1
```
