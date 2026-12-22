# Next steps

_Last updated: 2026-12-21._ Ordered queue. Items marked **(blocked)** wait on an item in the
blockers table of `docs/PROJECT_STATE.md`. Pilot checklist: `docs/PILOT_READINESS.md`.

## Now

1. Review and merge PR #1 (foundation), then PR #3, #4 (research), #2 (cost model), then the
   healthcare pack PR.
2. Laptop voice test (free): run the browser voice call with IndicConformer + Kokoro
   (+ Gemma 4 12B extractor) on the owner's RTX 4050; record transcripts and per-stage timings
   as EXP-0002. Turn recorded calls into speech versions of the scenario suites.
3. Measure the LLM extractor on the held-out phrasings: does it raise first-run coverage
   without accepting ungrounded values?

## Next, without authorisation

4. Widen phrase coverage from real test-call transcripts; add a clarifying question whenever a
   requested time or period does not match the slot about to be held.
5. Silero VAD in the voice loop; evaluate Smart Turn v3 on Hindi.
6. P5 foundations: tenant and agent tables, minute metering with pulse rounding, API keys,
   console for agent config; tenant isolation tests across the gateway.
7. Post-call pipeline: summary, disposition, signed webhooks to the clinic.
8. Deployment: container images, TLS, health checks, Prometheus metrics, log redaction policy.
9. Secret scanner in CI; pin container images by digest.

## After authorisation

10. **(blocked B1)** L4/L40S load test: latency at 10/25/50 concurrent calls, calls per GPU,
    cost per minute into `research/UNIT_ECONOMICS.md`.
11. **(blocked B2)** Telephony account and test number; first real call through Plivo or Exotel.
12. **(blocked B3)** MediVault API adapter onto `CONTRACT.md`.
13. **(blocked: legal)** Review of `docs/compliance/` drafts and calling-hour defaults.
