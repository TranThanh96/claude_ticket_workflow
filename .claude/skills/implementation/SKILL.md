---
name: implementation
description: "Implement one ticket from .claude/tasks/ test-first, as the implementer subagent /run-tickets dispatched, and report back DONE / BLOCKED / PARTIAL."
disable-model-invocation: true
source: https://github.com/mattpocock/skills
source_skill: skills/engineering/implement
status: adapted
license: MIT
note: "The BLOCKED report and Implementation Report templates below are this project's own addition, not from the upstream skill."
---

# Implementation

Implement the ticket you were pointed at (`.claude/tasks/<feature-slug>/NN-slug.md`).

## Boundary

You are an implementer, not the Main Agent. You implement one ticket and report back. Don't run
`grilling`, `to-spec`, `to-tickets`, `run-tickets`, `spec-review` or `update-memory-bank`; those
belong to the Main Agent. Never edit the ticket file, `SPEC.md` or `.claude/memory/`.

A git hook may suggest updating memory when you commit: ignore it, that's the Main Agent's job.

The user isn't watching this session. Anything that needs a decision goes into a **BLOCKED**
report, never a guess.

## Before you start

1. Read the ticket in full, then `SPEC.md` next to it, especially **Testing Decisions**.
2. Read `GLOSSARY.md` (if it exists) and the ADRs in `docs/adr/` for the area you're touching.
3. **Parallel mode**: confirm your worktree is based on the integration branch named in your
   prompt. If it isn't, reset onto that branch's tip.

## Process

1. Use `tdd` to build the ticket, at the seams the ticket lists. Those seams were already agreed
   with the user in `SPEC.md`: that is the confirmation `tdd` asks for, so don't stop to ask again.
   If the ticket needs a test at a seam `SPEC.md` doesn't name, that's a BLOCKED report, not a seam
   to invent.
2. Stay inside the ticket's scope. If you find you need to change something outside it, or take a
   materially different approach than the spec describes, stop and report BLOCKED *before* making
   that change.
3. Implement the smallest correct change. Avoid unrelated refactoring: refactoring happens at
   review time.
4. Run typechecking and single test files regularly, and the full test suite once at the end.
5. **Parallel mode**: merge the integration branch tip into your branch, and re-run the tests.
6. Commit to your branch (sequential mode: the integration branch you're on) with the trailer
   `Ticket: .claude/tasks/<feature-slug>/NN-slug.md`. Stage only the files you changed, by path:
   never `git add -A` or `git add .`, which would sweep in the Main Agent's ticket edits. Commit
   with `MEMORY_NUDGE=0 git commit ...`. If a git hook rejects the commit, don't bypass it
   (`--no-verify`, `SKIP=`): report PARTIAL with the hook's output.
7. Reply with the report below. That reply is everything the Main Agent gets from you.

## If you get blocked

Ambiguity in requirements or architecture, a seam the spec doesn't name, or a need to leave the
ticket's scope is a decision for the Main Agent, never yours to make silently. Stop and reply with:

```
# BLOCKED

## Problem
<what's ambiguous or contradictory>

## Why It Matters
<what breaks or gets built wrong if this is guessed at>

## Decision Needed
<the specific question the Main Agent / user must answer>

## Possible Options
<the choices you see, with tradeoffs>

## Technical Observation
<anything you found in the code that bears on the decision>
```

If instead you ran out of capability rather than clarity (the ticket was more than you could
finish), say so plainly in the report below, with status PARTIAL. The Main Agent decides whether
to retry it on a bigger model.

## Report back

```
# Implementation Report

## Task
<path to the ticket file>

## Status
DONE | BLOCKED | PARTIAL

## Changes
- ...

## Tests
- <test> — <seam it covers>

## Validation
- typecheck: PASS | FAIL
- tests: PASS | FAIL

## Commits
- <sha> <subject>

## Concerns
- ...
```
