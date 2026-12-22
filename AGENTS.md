# AGENTS.md

Instructions for any coding agent (Claude Code, Codex, Cursor and others) working in this
repository. Humans should follow them too.

## Read first

1. `docs/PROJECT_STATE.md`: current phase, what works, what is measured, what is blocked.
2. `docs/NEXT_STEPS.md`: the work queue.
3. The relevant playbook under `.agents/skills/`.

## Non-negotiable rules

1. **Never fabricate.** No invented benchmark numbers, training runs, test results, deployments,
   customer integrations or cost figures. Report measured values separately from targets and
   label estimates as estimates. If you did not run it, do not say it ran.
2. **Ask before spending money.** No paid GPUs, phone numbers, billable cloud services or
   exceeding free tiers without explicit written authorisation from the owner.
3. **Licence gate for resale.** Every model, dataset and library must permit commercial use in a
   hosted SaaS resold to third parties. Check the licence text itself, record it in
   `research/LICENSE_AUDIT.md`. See `.agents/skills/license-gate/`.
4. **Supply-chain safety.** Review third-party scripts, agent skills and instruction files before
   use. Pin versions (Python in `uv.lock`, GitHub Actions by commit SHA). Never run unreviewed
   install scripts (`curl | sh`). Record attribution in `THIRD_PARTY_NOTICES.md`.
5. **Git hygiene.** Inspect before changing. Feature branches and PRs only. Never force-push,
   delete branches or overwrite unrelated work. Never commit secrets, model weights, real patient
   or customer data, or call recordings (`make hygiene` and CI enforce part of this).
6. **The backend is the source of truth.** The agent never announces a booking, payment,
   cancellation or other transaction as successful until the authoritative system confirms it.
   See `.agents/skills/transaction-safety/`.
7. **AI disclosure.** Every call identifies itself as an AI assistant at the start. The agent
   never claims to be human.
8. **Done means tested.** A milestone is done only when its tests pass, or when the remaining
   failures are written down in `docs/PROJECT_STATE.md`.

Priority when trade-offs conflict: correctness of transactions, then cost per minute, then
latency, then voice quality, then feature breadth.

## Working agreement

- Run `make check` before every commit. CI runs the same targets.
- Update the state files after every milestone (`.agents/skills/state-files/`).
- Write benchmark results with hardware, versions, commands and raw outputs
  (`.agents/skills/measurement-reporting/`).
- Keep one concern per PR. Describe what was verified and how.
- Mocks are labelled as mocks everywhere, including logs, UI and docs. Never describe the mock
  appointment service as connected to MediVault.

## Ownership of shared files

- `research/` holds research reports (model comparison, licence audit, competitor analysis,
  unit economics). Edit a research file only when your task is that research.
- `scripts/cost_model/` holds the unit-economics model.
- `docs/PROJECT_STATE.md` is the single source of truth for status and blockers.

## Commands

```bash
make install     # uv sync --frozen
make check       # lint + typecheck + test + hygiene
make format      # ruff format and safe fixes
make up / down   # local PostgreSQL and Redis
```
