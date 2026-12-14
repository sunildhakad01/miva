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
