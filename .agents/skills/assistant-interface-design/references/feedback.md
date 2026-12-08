# Incorporating trial feedback

Keep accepted guidance in SKILL.md and client-specific guidance in
client-adapters.md. Use the existing task/change record for individual trials;
do not create a new design report for each button edit.

For a meaningful observation, retain what another developer needs:

- User goal and observed obstacle, in the user's terms when useful.
- Client, OS, size/scaling and relevant version; screenshot or reproduction when
  available. Do not infer the platform from appearance alone.
- Evidence versus hypothesis: for example, invisible launch progress is an
  observation; a slow backend is one possible explanation.
- Chosen change and why it helps the task; identify a proposal as a proposal.
- What was actually exercised and any remaining client-specific limit.

After the trial, decide whether the result changes a shared product principle,
a client adapter, or just one implementation. Explicit maintainer choices can
be adopted immediately. Otherwise seek repeated or well-explained evidence
before turning a layout preference into a rule for every client.

Examples of accepted choices already reflected in this skill: English interface
with user-selected conversation language; Assistant naming; separate create and
manage flows; visible JupyterLab startup; readable fonts; guides adapted within
a study; explicit save/restart choices. Their exact widget layout remains
changeable. Preferred AI startup, a local LLM and a VS Code panel remain planned,
not established behavior.

When a decision changes, replace the obsolete instruction and explain the new
choice in the relevant change record. Do not retain both rules and make future
agents guess which applies. Protect private study content, paths and credentials
when retaining or sharing trial evidence.
