# Next steps

_Last updated: 2026-12-14._ Ordered queue. Items marked **(blocked)** wait on an item in the
blockers table of `docs/PROJECT_STATE.md`.

## Now

1. **(blocked B0)** Push the P0 branch, open the PR and confirm CI is green on GitHub. This closes
   the P0 exit gate.
2. P1 desk research in parallel threads: licence audit, model shortlist, competitor analysis
   (`research/`), and cost model v1 (`research/UNIT_ECONOMICS.md`, `scripts/cost_model/`).

## Next, without authorisation

3. Healthcare slot engine on PostgreSQL (P3 groundwork): schema, holds with expiry, atomic
   booking, idempotency keys, and concurrency tests proving zero double bookings.
4. Provider-agnostic interfaces for STT, LLM, TTS and telephony in `packages/schemas`, with
   stub implementations for CPU tests.
5. Control-plane foundations: tenant and agent-definition schemas, minute metering with
   configurable pulse rounding, tenant-isolation tests.
6. Add a secret scanner to CI and pin container images by digest.

## After authorisation

7. **(blocked B1, B5)** Benchmark the P1 shortlist on rented GPUs; record runs in
   `docs/EXPERIMENT_LOG.md` and `research/BENCHMARK_RESULTS.md`.
8. **(blocked B2)** Telephony provider account and the first real call (P4).
9. **(blocked B3)** MediVault API adapter.
10. **(blocked B4)** Artifact storage for checkpoints and benchmark outputs.
