# Pilot readiness checklist

_Last updated: 2026-12-21._ What has to be true before MIVA takes calls for a paying pilot
clinic, and where each item stands. "Done" means built and covered by tests in this repository;
nothing here has run on a real phone call yet.

**Verdict: not pilot-ready yet.** The free software work for the healthcare pack is in place.
The remaining items need the owner's spend approval, MediVault API access, measurements on a
GPU, or a lawyer.

## 1. Transaction correctness (priority 1)

| Item | Status | Evidence |
|---|---|---|
| Zero double bookings under concurrency | Done (mock backend) | `test_two_concurrent_callers_same_slot_exactly_one_wins` (20 parallel bookings, 1 wins); `test_concurrent_confirmations_never_double_book` (5 calls confirm the same slot) |
| Idempotent retries (no duplicate on timeout) | Done | `test_retry_with_same_key_returns_same_booking`; `test_timeout_after_commit_no_claim_and_no_duplicate` |
| Agent never claims success before the backend confirms | Done | Output guard on every reply; `test_all_non_success_templates_pass_guard`; scenario runner checks every turn |
| No invented patient name, phone or date | Done | Name/phone only from caller words or confirmed caller ID; LLM values grounded (`test_llm_nlu.py`); `test_no_booking_without_name_and_phone_from_caller` |
| Read-back and explicit confirmation before any change | Done | Booking, reschedule and cancel all confirm first |
| Identity check before cancel/reschedule (phone + name) | Done | `test_cancel_requires_phone_and_name`, scenario `cancel-wrong-name` |
| Atomic reschedule; holds with expiry; holidays, leave, breaks, slot lengths | Done | `test_mock_backend.py` |
| Workflow success >= 98% on controlled tests | Done on text: 86/86 main suite; later suites 15/15 and 12/12 **after** fixes (first runs 9/15 and 10/12) | `tests/healthcare/test_scenarios.py`, `scripts/run_scenarios.py`, `docs/EXPERIMENT_LOG.md` EXP-0001 |
| Same on real speech (STT errors included) | **Not measured** | Needs recorded test calls through IndicConformer |
| Real MediVault backend | **Blocked (B3)** | Mock only. Adapter maps MediVault onto `CONTRACT.md` when access exists |

## 2. Safety and trust

| Item | Status |
|---|---|
| AI disclosure in every greeting | Done: config refuses a greeting without it; tested |
| Emergency phrases -> 112/108 message + immediate transfer | Done (Hindi, Hinglish, English phrase list); needs clinical review of the phrase list |
| No medical advice | Done: refusal + offer to book |
| Prompt injection cannot skip verification or confirmation | Done: workflow is deterministic; tested |
| Human handoff with summary | Done in workflow; carrier transfer is a provider REST call, wired as a hook, untested live |
| Recordings off by default; notice required to enable | Done (config validation) |
| PII in logs | Partial: call summaries keep only phone last 4 digits; full log redaction policy not written |

## 3. Voice quality and latency

| Item | Status |
|---|---|
| STT: IndicConformer-600M wired | Code done; laptop benchmark 13% WER on phone-quality Hindi (research, 2026-12-15). Hinglish and English callers not measured |
| TTS: Kokoro `hf_alpha` wired, sentence streaming | Code done; owner's listening preference only. Blind MOS with several listeners **not done** |
| LLM: Gemma 4 12B / Qwen3-8B as optional gap-filler | Code done; not needed for the scripted suites. Its effect on real calls **not measured** |
| Barge-in | Code done and tested with test doubles; real reaction time **not measured** |
| Median end-of-turn to first audio < 1 s | **Not measured** on target hardware. Needs the browser call on the laptop GPU, then an L4 |
| English replies with a Hindi voice | Open: `hf_alpha` is a Hindi voice; English sentences need listening checks |

## 4. Telephony and operations

| Item | Status |
|---|---|
| Plivo and Exotel media-stream adapters | Code done, unit-tested on message shapes; **no live call (B2)** |
| Outbound gate: consent, DND, sender registration, calling window | Done in code; window defaults must be confirmed by legal |
| Calls per GPU and cost per minute | **Not measured (B1)**: needs the paid L4 load test |
| Deployment (containers, TLS, autoscaling, backups) | Not started |
| Monitoring and alerting (Prometheus/Grafana, SLOs) | Not started |
| Runbook | Draft: `docs/RUNBOOK.md` (local and laptop) |
| Multi-tenant console, metering, billing | Not started (P5) |

## 5. Legal and compliance (needs a lawyer before launch)

| Item | Status |
|---|---|
| DPDP: MIVA as data processor, DPA with each clinic | Draft template: `docs/compliance/DPA_TEMPLATE_DRAFT.md` |
| TRAI: AI calls as A2P, 1600/1601 series, CLI declaration, calling hours | Checklist: `docs/compliance/TRAI_CHECKLIST.md`; research in `research/REGULATORY_CHECKS.md` (PR 3) |
| Health data handling and retention | Not started |
| Caller-facing privacy notice | Not started |

## What the owner needs to decide or provide

1. **GPU load test (B1)**: about ₹49-102/hour on E2E L4/L40S, to measure latency and calls per GPU.
2. **Telephony account and a test number (B2)**: Plivo or Exotel; quote before buying.
3. **MediVault API docs and sandbox credentials (B3).**
4. **A pilot clinic**: doctors, schedules, fees, holidays, escalation number, consent wording.
5. **Legal review** of the DPA draft and the TRAI checklist.

Free next step that needs only the owner's laptop: run the browser voice test call with real
models (`docs/RUNBOOK.md`, section 3) to get first real latency and speech-error numbers.
