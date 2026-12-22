# Project state

_Last updated: 2026-12-21 (P3 healthcare pack on mock backend)._ Update after every milestone; see
`.agents/skills/state-files/`.

## Current phase

P0 setup is in PR #1, P1 research in PR #3/#4, cost model in PR #2 (all awaiting merge).
**P3 (healthcare pack on mock backend)** is built in this branch and its gate is met on text;
P2 (voice loop) and P4 (telephony) code exists but has not run on GPUs or a real phone line.
See `docs/PILOT_READINESS.md` for the pilot checklist.

| Phase | Gate | Status |
|---|---|---|
| P0 | CI green, state files | Met (PR #1) |
| P1 | Selection report with measured numbers | Partial: laptop measurements, provisional selection (PR #3/#4); GPU load test blocked (B1) |
| P2 | Median end-of-turn to first audio < 1 s on target hardware | Code done (`voice/`), **not measured** |
| P3 | >= 98% workflow success in controlled tests; zero double bookings | **Met on text** (86/86, 15/15, 12/12 after fixes; first runs 9/15 and 10/12 on new phrasings). Not yet on speech |
| P4 | Real phone call end to end | Adapters done (Plivo, Exotel), **blocked (B2)** |

## What exists

- **Mock appointment backend** (`verticals/healthcare/mock_backend`): PostgreSQL slot engine with
  schedules, breaks, slot lengths, leave, holidays, holds with expiry, idempotency keys, atomic
  reschedule, identity-checked cancel, waiting list, notification outbox, audit log, two tenants.
  Contract in `CONTRACT.md`. Synthetic data only; not connected to MediVault.
- **Appointment client** (`integrations/medivault`): timeouts, safe retries, circuit breaker.
- **Dialogue engine** (`services/orchestrator`): deterministic workflow for book / reschedule /
  cancel / status / fees / timings / location; Hindi, English and Hinglish understanding with
  dates and times computed in code; emergency, medical-advice and prompt-injection handling;
  output guard against unconfirmed success claims; AI disclosure enforced by config; optional
  LLM extractor (Gemma 4 12B / Qwen3-8B) with grounding checks.
- **Voice loop** (`services/orchestrator/miva_orchestrator/voice`): VAD and turn segmentation,
  IndicConformer STT and Kokoro `hf_alpha` TTS providers, barge-in, per-stage timings.
- **Gateway** (`services/gateway`): text test calls API, browser test page with voice mode,
  Plivo and Exotel media-stream endpoints.
- **Telephony** (`integrations/telephony`): Plivo and Exotel adapters, mu-law/PCM codecs and
  resampling, outbound gate (consent, DND, sender registration, calling window).
- **Evaluation**: 113 scripted scenarios and `scripts/run_scenarios.py`.
- **Docs**: `PILOT_READINESS.md`, `RUNBOOK.md`, `compliance/` drafts (DPA outline, TRAI checklist).
- From P0: settings with production safety checks, hygiene script, docker compose, CI (now with
  PostgreSQL), Ruff, mypy strict.

## Measured results

- Laptop model benchmarks (RTX 4050): see `research/benchmarks/` in PR #3/#4.
- Text workflow scenario suites: EXP-0001 in `docs/EXPERIMENT_LOG.md`.
- No latency, calls-per-GPU, MOS or real-call numbers yet. Targets in the master prompt
  (Sections 2 and 9) are targets, not results.

## Environment inspected on 2026-12-14

| Item | Finding |
|---|---|
| Repository | `sunildhakad01/miva` was empty (no commits). It is **public**; a commercial product likely wants it private. |
| Build environment | Ephemeral cloud container: 4 vCPU (Intel Xeon @ 2.30 GHz), 15 GB RAM, **no GPU**, Docker 29.9, Python 3.12/3.13, uv 0.11.32, Node 22. Suitable for CPU work, CI and mock mode only. |
| GPU compute | **None available.** All model benchmarks (P1), latency gates (P2) and calls-per-GPU measurements (P6) need a GPU. |
| Owner's own computer | Linked to the project but was not reachable during inspection; not assessed. |
| Network | Allow-listed egress (GitHub, PyPI, npm, Docker registries, major clouds). Hugging Face is not on the list, so model downloads from this container will need the allow-list widened. |

## Blockers needing the owner's authorisation or action

| # | Blocker | What it blocks | Needed from owner |
|---|---|---|---|
| B0 | ~~GitHub push access~~ **Resolved 2026-12-14**: the owner installed the Claude GitHub App. | — | — |
| B1 | **GPU spend.** No GPU in the build environment. | P1 benchmarks on real hardware, P2 latency gate, P6 calls-per-GPU | Authorise a provider and a budget (e.g. hourly cap and monthly ceiling). Provider choice comes from the cost model in `research/UNIT_ECONOMICS.md`. |
| B2 | **Telephony account.** No Indian SIP/CPaaS account or numbers. | P4 real phone calls, telephony cost quotes | Authorise opening an account and renting test numbers; provider chosen by research |
| B3 | **MediVault API access.** No API docs or credentials. | Real backend integration in `integrations/medivault/` | API documentation, a sandbox base URL and credentials. Until then the healthcare pack uses a clearly labelled mock backend. |
| B4 | **Google Drive (or object storage) access.** | Storing checkpoints, datasets, benchmark outputs off the ephemeral container | A private folder and a service account, or an S3-compatible bucket |
| B5 | **Hugging Face access and egress.** Some candidate weights are gated; `huggingface.co` is not on this environment's network allow-list. | Downloading model weights for P1 | An HF token (read-only) and adding Hugging Face hosts to the environment allow-list, or running benchmarks on the GPU host instead |

Nothing that costs money has been provisioned.

## Known failures and gaps

- Rule-based understanding misses unseen phrasings: first runs on new scenario sets passed 60%
  and 83% before fixes (EXP-0001). Two of those misses booked a slot other than the one the
  caller meant (the read-back stated it). Speech recognition errors will add to this.
- English replies are spoken by a Hindi voice (`hf_alpha`); not checked by listening.
- Carrier hang-up/transfer REST calls are hooks only; no live provider test.
- Test PostgreSQL must be UTF-8 (`createdb -E UTF8`); a SQL_ASCII database rejects Devanagari.
- No monitoring, deployment, metering or console yet.

- Container images in `docker-compose.yml` are pinned by major version, not digest.
- No secret scanner (e.g. gitleaks) in CI yet; the hygiene script only catches private-key blocks.

## Parallel work in this project

- Model, licence and competitor research: writes under `research/`.
- Unit-economics cost model: `research/UNIT_ECONOMICS.md` and `scripts/cost_model/`.
