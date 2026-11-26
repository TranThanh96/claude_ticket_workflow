# Workflow: which skill, when

Don't force every task through every stage. Pick the row that matches, top to bottom.

| Task | Path |
| --- | --- |
| Trivial (obvious rename, tiny isolated fix) | implement directly → test |
| Bug | `debugging` → fix → test → troubleshooting.md if the cause wasn't obvious |
| Small feature | `to-spec` → implement it yourself with `tdd` → `spec-review` |
| Large feature / architectural | `grill-with-docs` → `to-spec` → `to-tickets` → `run-tickets` (ends with `spec-review`) → update memory |

- `grill-with-docs`: `grilling` (interview round by round until nothing is assumed) plus
  `domain-modeling` (sharpen terms into `GLOSSARY.md`, record hard-to-reverse decisions as ADRs in
  `docs/adr/`) in one session. Use `grilling` alone when no domain language or decision is at stake.
- `to-spec`: synthesize the conversation into `.claude/tasks/<feature-slug>/SPEC.md`, after agreeing
  the test seams with the user. No interview.
- `to-tickets`: cut the spec into tracer-bullet tickets, `.claude/tasks/<feature-slug>/NN-slug.md`,
  each with its blockers. Stops there.
- `run-tickets`: the Main Agent implements the tickets through fresh Claude subagents, sequentially
  or in parallel worktrees: rates each ticket's complexity to pick the model, verifies and merges
  each result, handles BLOCKED, and runs `spec-review` once at the end.
- `implementation`: what an implementer subagent does with one ticket — `tdd` at the spec's seams,
  commit, report DONE / BLOCKED / PARTIAL.
- `tdd`, `codebase-design`: the red → green loop, and the vocabulary for where seams and module
  interfaces belong.
- `spec-review`: does the diff follow this repo's standards, and does it do what the spec asked?
  Two axes in parallel sub-agents. Not Claude Code's built-in `/code-review`, which hunts bugs.
- `update-memory-bank`: as today, plus archiving a feature's tickets once every one is `done`.

Subagent model per ticket complexity: `.claude/routing.json` (copy from `.claude/routing.example.json`).
