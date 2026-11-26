# claude_ticket_workflow

**Spec-first planning for large features, and tickets the main agent dispatches to Claude subagents.**

> This is one person's own workflow: Claude Code as the **main agent** — it plans with you, writes
> the spec, breaks work into tickets, and verifies what comes back. Fresh Claude **subagents**
> implement one ticket each and report back.
> It fits how I work; it may not fit how you work. If you use this, **read it and adapt it to your
> own setup** — don't install it and follow it blindly.

The [claude_memory_bank](https://github.com/TranThanh96/claude_memory_bank) answers "what
happened before." It has nothing to say about "how do I break a big feature into pieces, hand each
piece to a fresh agent, and check what comes back." That's what this repo solves:

```
                         .claude/rules/workflow.md picks the path by task size
  trivial ───────────────────────────────────────────────────► implement → test
  bug     ── debugging ─────────────────────────────────────► fix → test
  small   ── to-spec ────────────────────────────────────────► implement with tdd → spec-review
  large   ── grill-with-docs → to-spec → to-tickets → run-tickets (→ spec-review) → update memory
```

`to-tickets` cuts a spec into tickets with `depends_on` edges, and only tickets whose blockers
are all done ever get worked on — that set is the **frontier**. `run-tickets` works it:

```
to-tickets writes:   01 (no blockers)   02 (blocked by 01)   03 (blocked by 01)
                            │
              run-tickets, on branch feature/<slug>
                            │
       rate 01's complexity against the code as it is now
       trivial → main agent does it      small/medium/large → fresh subagent on haiku/sonnet/sonnet
                            │
       subagent: tdd at the seams agreed in SPEC.md → commit → DONE / BLOCKED / PARTIAL
                            │
       main agent verifies (reruns tests, acceptance criteria, scope, test quality), merges
       BLOCKED: answers it from SPEC/ADRs when it can, asks you when it can't
                            │
                       01 → done
                            │
                            ▼
       02 and 03 join the frontier: one after the other (sequential)
       or at once, each in its own worktree (parallel)
                            │
       all done → spec-review on the whole branch → one fresh subagent fixes what it found
```

**Requirements:** `git`, `python3`, and an existing
[claude_memory_bank](https://github.com/TranThanh96/claude_memory_bank) install in the target
project. Using Claude Code and want both installed together with a guided `/init-agent` command?
See [claude_init_setup](https://github.com/TranThanh96/claude_init_setup).

## When do I need this?

Start with just the memory bank. Add this layer only once you actually hit its problem — every
skill here is one more thing to read, and grilling / spec / tickets cost real turns before any
code gets written.

| Situation | Add this layer? |
| --- | --- |
| Solo or small team, mostly trivial fixes / bugs / small features | No, the memory bank is enough |
| You plan large or architectural features and want a written spec before code | Yes |
| You want each ticket implemented by a fresh subagent and verified before it lands | Yes |
| You want a Standards-vs-Spec review of a whole feature (not just a bug hunt) | Yes |

## Install

```sh
git clone https://github.com/TranThanh96/claude_ticket_workflow.git ~/workspace/claude_ticket_workflow
~/workspace/claude_ticket_workflow/install.sh path/to/project
```

Files that don't exist in the target are copied as-is; existing files are never overwritten. If
the target already has `AGENTS.md`, the template is staged as `AGENTS.md.template` with a merge
prompt for your coding agent.

To change which model implements each complexity tier, copy `.claude/routing.example.json` to
`.claude/routing.json` and edit it (it uses the Agent tool's `haiku`/`sonnet`/`opus` aliases, so
it never goes stale).

**Upgrade** an existing install: `install.sh --upgrade path/to/project`. Template-owned files
(the skills, `workflow.md`, `routing.example.json`, `tasks_status.py`) are replaced with the new
version — unless you have uncommitted changes in them, in which case they're listed and left
alone. Files earlier versions shipped and this one dropped (`watch-delegate`, `ticket-review`,
`scripts/exchange_status.py`, `.agents/skills/exchange-check/`) are removed, under the same rule.
`AGENTS.md` is never overwritten, only staged as `.template`.

## The skills

**Planning**

- **`grill-with-docs`** — `grilling` and `domain-modeling` in one session: an interview, round by
  round, until nothing is silently assumed, while terms get pinned down in `GLOSSARY.md` and
  hard-to-reverse decisions get recorded as ADRs in `docs/adr/`.
- **`grilling`** — the interview alone, when no domain language or decision is at stake.
- **`domain-modeling`** — challenges fuzzy terms against `GLOSSARY.md` and the code, and offers an
  ADR only when a decision is hard to reverse, surprising without context, and a real trade-off.
- **`to-spec`** — agrees the test seams with you, then writes
  `.claude/tasks/<feature-slug>/SPEC.md`. No interview.
- **`to-tickets`** — cuts the spec into tracer-bullet tickets, `.claude/tasks/<feature-slug>/NN-slug.md`,
  each with its `depends_on`, and checks the breakdown with you. It doesn't implement anything.

**Building**

- **`run-tickets`** — `/run-tickets <feature-slug> [sequential|parallel]`. The main agent works the
  frontier: rates each ticket's complexity when it dispatches it (you don't have to), runs a fresh
  subagent on the matching model from `routing.json`, verifies each DONE report itself (reruns the
  tests, checks acceptance criteria, scope, and that the new tests aren't hollow), merges, and
  handles BLOCKED reports — answered from `SPEC.md` / ADRs / `GLOSSARY.md` when they already
  settle it, brought to you when they don't. Ends with `spec-review` on the whole feature. If you
  don't pick a mode it picks one: parallel when independent tickets touch different areas,
  sequential otherwise. Never merges the feature branch into your main branch.
- **`implementation`** — the subagent's side: `tdd` at the seams `SPEC.md` names, stay inside the
  ticket, commit with a `Ticket:` trailer, report DONE / BLOCKED / PARTIAL. It never edits ticket
  files; the main agent owns those.
- **`tdd`** — the red → green loop, one test and one slice at a time, with what makes a good test
  (`tests.md`) and when to mock (`mocking.md`).
- **`codebase-design`** — the vocabulary for deep modules, seams and interfaces that `tdd` and
  `to-spec` lean on when the shape of an interface is in question.
- **`debugging`** — the disciplined bug-diagnosis loop.

**Reviewing**

- **`spec-review`** — two parallel sub-agents check a diff against this repo's standards plus a
  Fowler smell baseline (**Standards**) and against the spec (**Spec**), reported side by side.
  Run once per feature by `run-tickets`, or by hand for any branch. Not Claude Code's built-in
  `/code-review`, which hunts bugs.

Review happens once per feature, not per ticket (as in upstream's `implement-spec`): per ticket,
the main agent's own checks and the tests are the gate; the Spec axis only means something against
the whole `SPEC.md`.

`scripts/tasks_status.py` shows ticket status without opening every file (`--frontier`: only the tickets that can start now). "update memory" (from
the memory-bank layer) archives a feature's tickets to `.claude/tasks/_archive/` once every ticket
in it is `done`.

`AGENTS.md` is inert for Claude Code itself: it reads `CLAUDE.md` and ignores `AGENTS.md` whenever
`CLAUDE.md` exists (which it does once the memory bank is installed), so there's no double-context
cost to shipping both.

## What's included

```
AGENTS.md                         # pointer for non-Claude coding agents working in the repo
.claude/routing.example.json      # ticket complexity → subagent model (copy to routing.json)
.claude/rules/workflow.md         # always loaded: which skill for which kind of task
.claude/skills/grill-with-docs/   # grilling + domain-modeling in one session
.claude/skills/grilling/          # the round-by-round interview
.claude/skills/domain-modeling/   # GLOSSARY.md and ADRs (formats included)
.claude/skills/to-spec/           # conversation → .claude/tasks/<feature>/SPEC.md
.claude/skills/to-tickets/        # spec → tickets with depends_on
.claude/skills/run-tickets/       # rate, dispatch, verify, merge, review
.claude/skills/implementation/    # what the subagent does with one ticket
.claude/skills/tdd/               # red → green loop, good tests, mocking
.claude/skills/codebase-design/   # deep modules, seams, interfaces
.claude/skills/debugging/         # disciplined bug-diagnosis loop
.claude/skills/spec-review/       # Standards + Spec review of a diff
.claude/tasks/                    # <feature-slug>/SPEC.md + NN-slug.md tickets, _archive/ once done
scripts/tasks_status.py           # ticket status table + depends_on validation
```

## Developing this template

```
python3 -m unittest discover -s tests -v   # end-to-end tests, stdlib only
```

CI runs on Linux and macOS (bash 3.2) with Python 3.9 and 3.12. A test fails if a file under
`.claude/` isn't listed in `install.sh`.

## Credits

Most skills here are adapted from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT):
`grilling`, `grill-with-docs`, `domain-modeling`, `to-spec`, `to-tickets`, `tdd`,
`codebase-design`, `debugging`, `implementation` (from `implement`), `run-tickets` (from
`implement-spec`) and `spec-review` (from `code-review`, renamed to stay clear of Claude Code's
built-in `/code-review`).
