---
name: git-workflow
description: Branch, commit and PR rules for MIVA. Use when starting any change, committing, or opening a pull request.
---

# Git workflow

1. Inspect first: `git status`, `git log --oneline -10`, and read `docs/PROJECT_STATE.md`.
   Do not overwrite or revert work you did not make.
2. Branch from an up-to-date `main`: `feat/<topic>`, `fix/<topic>`, `docs/<topic>`,
   `research/<topic>` (agent sessions may use their assigned `claude/<topic>` branch).
3. Keep one concern per branch. Commit after each verified step.
4. Before every commit run `make check`. If it fails, fix it or record the failure in
   `docs/PROJECT_STATE.md` before calling the step done.
5. Run `git diff --cached --stat` and read it. Nothing from the never-commit list in
   `data-and-secrets-hygiene` may appear.
6. Open a PR with: what changed, how it was verified (commands and their results), what is not
   done, and any blocker.

Never:

- force-push, rewrite history on a shared branch, or delete branches;
- commit directly to `main` (the only exception was the empty-repo initial commit);
- push an empty commit or close and reopen a PR to re-trigger CI;
- skip, disable or quarantine a test to get CI green.
