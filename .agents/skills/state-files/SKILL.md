---
name: state-files
description: How to keep docs/PROJECT_STATE.md and the other docs/ state files current. Use after every milestone, when a blocker appears or clears, and at the end of every work session.
---

# State files

Work sessions can stop at any time. The state files are how the next session resumes without
asking the owner again. Update them in the same PR as the work they describe.

| File | Update when | Rules |
|---|---|---|
| `docs/PROJECT_STATE.md` | Any milestone, blocker change, or known failure | Single source of truth. Separate **measured** from **target**. Every blocker names who must act and what exactly they must provide. Refresh the "Last updated" date. |
| `docs/NEXT_STEPS.md` | Queue changes | Ordered. Mark blocked items with the blocker id (B1, B2, ...). |
| `docs/DEVELOPMENT_PLAN.md` | Phase scope or gate changes | Keep the phase table aligned with the master prompt unless an ADR changes it. |
| `docs/ARCHITECTURE_DECISIONS.md` | A choice that is costly to reverse | Append a new ADR; supersede, never rewrite history. |
| `docs/EXPERIMENT_LOG.md` | Every benchmark, eval or training run | Append-only, using the template. See `measurement-reporting`. |

Checklist before ending a session:

- [ ] Does `PROJECT_STATE.md` say what works now, and what does not?
- [ ] Is every failing or skipped test listed under "Known failures and gaps"?
- [ ] Is every claim of "running" or "deployed" something you launched and verified?
- [ ] Is `NEXT_STEPS.md` item 1 the thing the next session should actually do?
