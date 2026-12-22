# Architecture decisions

Short decision records. Status is one of Proposed, Accepted, Superseded. Add new records at the
end; supersede rather than rewrite.

## ADR-0001: Modular monolith plus separate GPU worker pools

- Status: Accepted (2026-12-14), from the master prompt Section 6.
- Decision: Start with a modular monolith for control plane, orchestrator and integrations, with
  independently scalable STT, LLM and TTS worker pools shared across tenants. Split services
  only when measurement justifies it.
- Why: Cost per minute depends on GPU pooling across tenants and on keeping the CPU side cheap
  to run. Fewer services means fewer moving parts while the product is pre-pilot.
- Consequences: Clear module boundaries (`services/*`, `packages/*`) so later splits are cheap.

## ADR-0002: Python 3.12 with uv, Ruff and mypy for voice and AI services

- Status: Accepted (2026-12-14).
- Decision: Python 3.12 baseline. uv for environments with a committed `uv.lock`; Ruff for lint
  and format; mypy strict; pytest. The customer and admin consoles may use TypeScript later.
- Why: The speech and LLM ecosystem is Python-first. uv gives fast, reproducible, pinned installs
  (supply-chain rule). 3.12 is the newest version broadly supported by ML serving stacks; this
  will be revisited once P1 picks the serving engines.
- Consequences: MediVault's Express.js stack integrates over REST and JWT; no shared runtime.

## ADR-0003: Valkey instead of Redis for the Redis-protocol store

- Status: Accepted (2026-12-14).
- Decision: Use Valkey (BSD-3-Clause) wherever the architecture says Redis (sessions, slot holds,
  queues). Code talks the Redis protocol, so either server works.
- Why: Licence gate. Redis 7.4 and later moved from BSD to source-available licences
  (RSALv2/SSPLv1, with AGPLv3 added in Redis 8), which put conditions on offering it as part of a
  hosted service. Valkey is the Linux Foundation fork under BSD-3-Clause. The research thread
  should confirm this in `research/LICENSE_AUDIT.md`.
- Consequences: Managed offerings must also be Valkey-compatible (most major clouds offer one).

## ADR-0004: Actions and dependencies are pinned

- Status: Accepted (2026-12-14).
- Decision: GitHub Actions are pinned by full commit SHA with the tag in a comment. Python
  dependencies are pinned in `uv.lock`. Container images are pinned by major version for now and
  will move to digests before any production deployment.
- Why: Supply-chain rule in the master prompt.

## ADR-0005: The workflow owns the conversation; the LLM is an optional extractor

- Date: 2026-12-21. Status: accepted (revisit after speech tests).
- Context: on the laptop benchmarks no small open model passed the booking turns (best: Gemma 4
  12B 16/21 with a code-built date list). Transactions must never depend on model output.
- Decision: a deterministic state machine (`miva_orchestrator.workflow`) decides every step and
  speaks from fixed Hindi/English templates. A rule-based NLU understands each turn. The LLM, when
  configured, only fills fields the rules missed, from closed lists, with dates copied from a
  code-built list and names that must appear word for word in the caller's speech. Phone numbers
  never come from the model.
- Consequences: no hallucinated slots, prices or bookings by construction; cheap (an LLM call per
  turn is optional). Cost: phrasing coverage depends on the rules (see EXP-0001 first-run
  rates), and replies sound less varied. Free-form LLM phrasing can be added later behind
  `guards.check_reply`.

## ADR-0006: MIVA's own voice loop first, Pipecat integration later

- Date: 2026-12-21. Status: accepted.
- Context: research picked Pipecat for orchestration. MIVA needs barge-in, per-stage timings and
  carrier adapters that can be unit-tested without GPUs.
- Decision: a small asyncio voice session (`voice/session.py`) with `STT`, `TTS` and `Transport`
  interfaces. Pipecat can replace it behind the same workflow if measurement shows a gain.
- Consequences: fewer dependencies and full test coverage now; Silero VAD and Smart Turn are
  plug-ins via `SpeechDetector`.

## ADR-0007: Appointment contract with a PostgreSQL mock as the reference implementation

- Date: 2026-12-21. Status: accepted.
- Decision: the agent talks to an HTTP contract (`verticals/healthcare/mock_backend/CONTRACT.md`)
  with idempotency keys, holds and identity checks. The mock implements it on PostgreSQL with an
  advisory lock per slot plus a partial unique index, so double bookings are impossible even if
  application code is wrong. The real MediVault API will be adapted to the same contract.
- Consequences: MediVault's API must be able to give idempotent booking and atomic reschedule, or
  the adapter must add them; this is a question for MediVault's API team (B3).
