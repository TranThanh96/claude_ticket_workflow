---
name: to-tickets
description: Break a plan, spec, or the current conversation into a set of tracer-bullet tickets under .claude/tasks/<feature-slug>/, one file per ticket, each declaring its blocking edges. Implement them afterwards with /run-tickets.
disable-model-invocation: true
---

# To Tickets

Break a plan, spec, or conversation into a set of **tickets**: tracer-bullet vertical slices, each declaring the tickets that **block** it.

## Process

### 1. Gather context

Work from whatever is already in the conversation context. If the user passes a reference (a feature slug or a spec path) as an argument, read the full spec, normally `.claude/tasks/<feature-slug>/SPEC.md`.

### 2. Explore the codebase (optional)

If you have not already explored the codebase, do so to understand the current state of the code. Ticket titles and descriptions should use the project's domain vocabulary from `GLOSSARY.md` (if it exists), and respect ADRs in `docs/adr/` in the area you're touching.

Look for opportunities to prefactor the code to make the implementation easier. "Make the change easy, then make the easy change."

### 3. Draft vertical slices

Break the work into **tracer bullet** tickets.

<vertical-slice-rules>

- Each slice cuts a narrow but COMPLETE path through every layer (schema, API, UI, tests): vertical, NOT a horizontal slice of one layer
- A completed slice is demoable or verifiable on its own
- Each slice is sized to fit in a single fresh context window
- Any prefactoring should be done first

</vertical-slice-rules>

Give each ticket its **blocking edges**: the other tickets that must complete before it can start. A ticket with no blockers can start immediately.

**Wide refactors are the exception to vertical slicing.** A **wide refactor** is one mechanical change (rename a column, retype a shared symbol) whose **blast radius** fans across the whole codebase, so a single edit breaks thousands of call sites at once and no vertical slice can land green. Don't force it into a tracer bullet; sequence it as **expand–contract**. First expand: add the new form beside the old so nothing breaks. Then migrate the call sites over in batches sized by blast radius (per package, per directory), each batch its own ticket blocked by the expand, keeping CI green batch to batch because the old form still exists. Finally contract: delete the old form once no caller remains, in a ticket blocked by every migrate batch. When even the batches can't stay green alone, keep the sequence but let them share an integration branch that all block a final integrate-and-verify ticket; green is promised only there.

### 4. Quiz the user

Present the proposed breakdown as a numbered list. For each ticket, show:

- **Title**: short descriptive name
- **Blocked by**: which other tickets (if any) must complete first
- **What it delivers**: the end-to-end behaviour this ticket makes work

Ask the user:

- Does the granularity feel right? (too coarse / too fine)
- Are the blocking edges correct: does each ticket only depend on tickets that genuinely gate it?
- Should any tickets be merged or split further?

Iterate until the user approves the breakdown.

### 5. Write the ticket files

Write one file per approved ticket under `.claude/tasks/<feature-slug>/NN-slug.md` (next to
`SPEC.md`), numbered from `01` in dependency order (blockers first). One ticket per file, never a
single combined file. Use the template below.

Leave `complexity` empty: `/run-tickets` rates each ticket when it dispatches it, against the code
as it stands by then, and picks the subagent's model from that rating.

`status` moves `ready → in-progress → done`, or stops at `blocked` when a decision is needed. Only
the Main Agent edits ticket files; implementer subagents never do.

<ticket-template>

```
---
id: <NN>
title: <Ticket title>
status: ready
depends_on: [<ids of the tickets that block this one; empty if none>]
assigned_to: null
complexity: null
---

**What to build:** the end-to-end behaviour this ticket makes work, from the user's perspective,
not a layer-by-layer implementation list.

**Seams:** which of the seams agreed in `SPEC.md` this ticket tests at.

- [ ] Acceptance criterion 1
- [ ] Acceptance criterion 2
```

</ticket-template>

Avoid specific file paths or code snippets: they go stale fast. Exception: if a prototype produced a snippet that encodes a decision more precisely than prose can (state machine, reducer, schema, type shape), inline it and note briefly that it came from a prototype. Trim to the decision-rich parts, not a working demo, just the important bits.

Do not modify `SPEC.md`: tickets reference it, they don't rewrite it.

### 6. Hand off

Show the ticket board (`python3 scripts/tasks_status.py --feature <feature-slug>`) and tell the user
the next step is `/run-tickets <feature-slug>`. Don't start implementing here.
