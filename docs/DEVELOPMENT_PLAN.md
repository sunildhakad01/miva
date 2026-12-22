# Development plan

Phases run in order. A phase starts only when the previous exit gate is met or its gap is
written down in `docs/PROJECT_STATE.md`. Bias toward P2–P7: a sellable product on pretrained
models beats an unfinished one on fine-tuned models.

Priority when trade-offs conflict: correctness of transactions, cost per minute, latency, voice
quality, feature breadth.

| Phase | Goal | Exit gate | Needs authorisation |
|---|---|---|---|
| **P0. Setup** | Inspect repo and environment; playbooks, state docs, CI skeleton | CI green; `docs/PROJECT_STATE.md` exists | GitHub access (B0) |
| **P1. Research and benchmarks** | Licence audit, model shortlist, benchmarks on real hardware, cost model v1 | Selection report with measured numbers and cost per minute | GPU spend (B1), HF access (B5) |
| **P2. Single-tenant voice loop** | Browser call: VAD → streaming STT → LLM → streaming TTS, with barge-in | Median end-of-turn to first audio < 1 s on target hardware | GPU (B1) |
| **P3. Healthcare pack on mock backend** | Booking, reschedule, cancel with tests; slot engine | ≥ 98% workflow success in controlled tests; zero double bookings | None (mock). Real API needs B3 |
| **P4. Telephony** | One Indian SIP/telephony provider plus provider-agnostic adapter | Real phone call works end to end | Telephony account and spend (B2) |
| **P5. Multi-tenant platform** | Tenants, agent config, metering, console, API keys, outbound campaigns | Two isolated test tenants run in parallel; usage metered correctly | None for dev |
| **P6. Load and cost validation** | Load tests at 10/25/50/100 concurrent calls | Measured calls-per-GPU and cost per minute within budget, or documented gap | GPU (B1) |
| **P7. Pilot readiness** | Security hardening, compliance docs, runbooks, monitoring, SLAs | Ready to onboard a paying pilot | Legal review |
| **P8. Fine-tuning and optimisation** | Only where evaluation shows a gap | Measured improvement over baseline, no cost regression | GPU (B1) |
| **P9. Scale, languages, verticals** | Add languages and packs | Per-language evaluation gates pass | — |

## Work that does not need authorisation (can run now)

- P1 desk research: licence audit, competitor analysis, cost model v1 from published prices.
- P3 healthcare pack against the mock backend: slot engine with concurrency tests, workflow state
  machine, tool schemas, evaluation scenarios.
- P5 control-plane foundations: tenant model, agent definition schema, metering with pulse
  rounding, API keys, tenant-isolation tests.
- P2 plumbing on CPU: provider-agnostic STT/LLM/TTS interfaces, session orchestrator, VAD and
  barge-in logic tested with recorded synthetic audio and stub models.

## Architecture defaults (see `docs/ARCHITECTURE_DECISIONS.md`)

Modular monolith plus separate GPU worker pools; Python for voice and AI services; PostgreSQL
as system of record; Redis-protocol store (Valkey) for sessions, holds and queues; provider-
agnostic interfaces for STT, TTS, LLM and telephony; self-hosted models by default.
