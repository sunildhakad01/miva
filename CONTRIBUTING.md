# Contributing to MIVA

## Workflow

1. Read `docs/PROJECT_STATE.md` and `AGENTS.md`.
2. Branch from `main`: `feat/<topic>`, `fix/<topic>`, `docs/<topic>`, `research/<topic>`
   (agent sessions may use `claude/<topic>`).
3. Make the change with tests. Run `make check`.
4. Open a pull request. Say what changed, how it was verified (commands and results), and what
   is not done.
5. CI must be green before merge. Squash-merge into `main`.

Never force-push to shared branches, delete others' branches, or commit to `main` directly.

## Tests

- Unit tests live in `tests/` (or next to a service once services exist) and run with `pytest`.
- Transaction code (bookings, payments, cancellations) needs concurrency tests that prove there
  are no double bookings, plus idempotency tests.
- Tenant-facing code needs tenant-isolation tests.
- A test that is skipped or marked expected-to-fail must have a reason and a line in
  `docs/PROJECT_STATE.md`.

## Style

- Python 3.12, formatted and linted with Ruff, type-checked with mypy in strict mode.
- Small modules, explicit types, no hidden global state.
- Mock services and test data are labelled as such in code, logs and docs.

## Dependencies

- Add a dependency only after checking its licence permits commercial SaaS resale. Record it in
  `research/LICENSE_AUDIT.md` (models and datasets) or `THIRD_PARTY_NOTICES.md` (libraries).
- Pin versions: `uv add` updates `uv.lock`; GitHub Actions are pinned by commit SHA.
- Never run unreviewed install scripts.

## Commit messages

Imperative subject under 72 characters, a body explaining why when it is not obvious.
