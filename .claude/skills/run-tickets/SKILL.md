---
name: run-tickets
description: "Implement a feature's tickets from .claude/tasks/<feature-slug>/: rate each ticket's complexity, dispatch it to a fresh Claude subagent on a matching model (sequentially, or in parallel worktrees), verify and merge each result, then run spec-review on the whole feature. Run after /to-tickets."
disable-model-invocation: true
source: https://github.com/mattpocock/skills
source_skill: skills/engineering/implement-spec
status: adapted
license: MIT
---

# Run Tickets

Usage: `/run-tickets <feature-slug> [sequential|parallel]`

You are the **Main Agent**. You don't implement tickets yourself (except `trivial` ones): you rate,
dispatch, verify, merge, and keep the ticket files up to date. Each ticket is implemented by a
**fresh implementer subagent** that follows `.claude/skills/implementation/SKILL.md`.

The goal is the whole spec implemented on one **integration branch**, every ticket `done`.

The tickets are a **task graph**, not a list of steps. The **frontier** is every ticket whose
`depends_on` are all `done`.

Talk to subagents through **context pointers**: absolute paths to `SPEC.md`, the ticket, notes,
and earlier commits. Don't paste or summarise what a pointer already gives them.

## 1. Load the feature

1. Read `.claude/tasks/<feature-slug>/SPEC.md` and every ticket file next to it. Run
   `python3 scripts/tasks_status.py --feature <feature-slug>`; stop and report if it shows errors
   (for example a `depends_on` pointing nowhere). From here on,
   `python3 scripts/tasks_status.py --feature <feature-slug> --frontier` lists the frontier.
2. **Resuming?** A ticket already `in-progress` means an earlier run was interrupted and its
   subagent is gone. Look for its leftovers (uncommitted changes, a worktree or branch named
   after the ticket), ask the user whether to keep or discard them, then treat it as `ready`.
3. Create or check out the integration branch `feature/<feature-slug>`, branched from the current
   branch. Note the commit it starts from: that's the fixed point for the final review.
4. (Optional) If several tickets need the same codebase or documentation exploration, run one
   exploration subagent first and have it save markdown notes to a directory outside the repo.
   Pass that path to every implementer, so they implement rather than explore.

## 2. Pick the mode

If the user named one, use it. Otherwise choose, and say which in one line:

- **parallel** when the task graph will put two or more independent tickets in the frontier at
  once and they touch different areas of the code;
- **sequential** otherwise: a mostly linear chain, tickets that all touch the same files, or a test
  suite that can't run twice at the same time.

| | sequential | parallel |
| --- | --- | --- |
| Where the subagent works | the main checkout, on the integration branch | its own worktree and branch (`Agent` with `isolation: "worktree"`), started from the integration branch tip |
| How many at once | one; wait for it before dispatching the next | every frontier ticket, run in the background |
| Getting the work onto the integration branch | the subagent commits there directly | you merge its branch after verifying it (step 5) |
| Your rule while it runs | don't touch the working tree | don't touch any worktree; keep dispatching as the frontier grows |

## 3. Rate each ticket as you dispatch it

Rate a ticket when you're about to dispatch it, not upfront: by then the tickets before it have
landed and you can see the real shape of the code. Don't ask the user to rate. Write the rating to
the ticket's `complexity` field and report it in one line ("#03 → medium → sonnet").

| Rating | Looks like | Who implements it |
| --- | --- | --- |
| `trivial` | One obvious change in one place: no new seam, no new interface, nothing to decide | You, directly (step 4) |
| `small` | One seam, a few files, follows a pattern the code already has | subagent on `claude.small` |
| `medium` | Several files or seams, or a new interface, or a little ambiguity left | subagent on `claude.medium` |
| `large` | A new module or abstraction, many modules touched, a wide-refactor batch, or real ambiguity | subagent on `claude.large` |

Models come from the `claude` block of `.claude/routing.json` (fall back to
`.claude/routing.example.json`). When unsure between two ratings, take the higher one: a retry costs
more than the bigger model.

## 4. Dispatch

For each ticket you take from the frontier:

1. Set `status: in-progress` and `assigned_to` (`main` for `trivial`, otherwise `subagent`).
2. **`trivial`**: implement it yourself with `tdd`, run the tests, commit to the integration branch
   with a `Ticket: .claude/tasks/<feature-slug>/NN-slug.md` trailer, set `status: done`. Next.
3. **Otherwise** spawn a fresh subagent with the `Agent` tool, on the rated model, named
   `ticket-<feature-slug>-<NN>` so you can message it later (parallel mode: `isolation: "worktree"`,
   run in the background). The prompt:

   > Implement the ticket at `<abs path to ticket>`. Read and follow
   > `<abs path>/.claude/skills/implementation/SKILL.md`. Spec: `<abs path to SPEC.md>`.
   > Mode: `<sequential | parallel>`. Integration branch: `feature/<feature-slug>`.
   > `[Exploration notes: <path>.]`

## 5. Verify, then accept

When a subagent reports **DONE**, check it before accepting. A self-reported pass is not evidence.

1. Run the full test suite yourself: in its worktree (parallel) or the main checkout (sequential).
2. Read the diff against the ticket: every acceptance criterion met; nothing outside the ticket's
   scope.
3. Read the new tests: they test at the ticket's seams from `SPEC.md`, through the public
   interface, and aren't tautological (see `tdd`'s anti-patterns).

All pass → **parallel**: merge its branch into the integration branch and run the tests there
once more. If the merge conflicts, hand it to a fresh merger subagent with both branch names and
the ticket, then re-run the tests. **Both modes**: set `status: done`, commit the ticket file
yourself (`MEMORY_NUDGE=0 git commit .claude/tasks/<feature-slug>/`; memory waits for the end of
the feature), and go back to step 4 for any tickets that just joined the frontier, straight away.

A subagent that reports PARTIAL because a git hook rejected its commit can't fix that itself:
bring the hook's output to the user and wait, don't bypass the hook.

A check fails → send the subagent exactly what failed, with `SendMessage`, and wait for a new
report. Same for a **PARTIAL** report. Count these rounds; after 3 on one ticket, stop and bring it
to the user with what was tried.

## Keeping your context small

Every report, diff and test run lands in your context, and a long feature will fill it. Everything
you need to carry on is on disk: the ticket files, `SPEC.md`, the integration branch. So after a
ticket is `done` and committed, and no subagent is running, nothing is lost by compacting. At
such a point, once several tickets have landed or the context is getting full, tell the user in
one line that it's a good moment to `/compact`. After any compaction, manual or automatic, rerun
step 1 (resuming) before dispatching again.

## 6. On BLOCKED

Don't escalate by reflex. Check `SPEC.md`, the ADRs in `docs/adr/`, `GLOSSARY.md`, and
`.claude/memory/` for the answer:

- **Already answered there** → the ticket drifted from a settled decision. Send the subagent the
  answer and where it comes from, with `SendMessage`. Add a line under `## Notes` in the ticket
  (create the section if needed) saying what you clarified.
- **Not answered anywhere** → it's a new decision. Set `status: blocked`, add the subagent's report
  under `## Notes`, and bring it to the user. If it changes the spec, suggest
  `/grill-with-docs` → `/to-spec` → `/to-tickets` for just the affected part. In parallel mode,
  keep running tickets that don't depend on the blocked one.

If the subagent says it ran out of **capability** rather than clarity, offer the user a retry on
`claude.escalation`; don't retry on a bigger model without asking.

## 7. Finish the feature

Once every ticket is `done`:

1. Run `spec-review` on the integration branch, with the commit noted in step 1 as the fixed point
   and this feature's `SPEC.md` as the spec.
2. Give every hard violation it reports to **one** fresh implementer subagent (`claude.medium`
   model) to fix, then verify as in step 5. Put judgement calls in your summary for the user
   instead.
3. Remove any worktrees left from parallel mode.
4. Report: the ticket board, the integration branch and its commits, the review result, and what
   is left for the user (merging the branch, opening a PR). Suggest "update memory", which archives
   the feature's tickets.

Don't merge the integration branch into the main branch yourself: that's the user's call.
