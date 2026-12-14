# MIVA Model Selection — PROVISIONAL

> **PROVISIONAL until GPU benchmarks run.** This selection is based on licence checks and desk
> research only. No MIVA latency, quality or concurrency figure exists yet. See
> [BENCHMARK_PLAN.md](BENCHMARK_PLAN.md). Decision rule (master prompt Section 2): pick the
> cheapest stack that meets the Section 9 quality gates.

Date: 2026-12-14.

## Provisional stack

| Layer | Primary pick | Backup | Why (provisional) |
|---|---|---|---|
| Orchestration | **Pipecat** (BSD-2) | LiveKit Agents (Apache-2.0) | Permissive, model-agnostic, fast to prototype with self-hosted models. |
| Telephony gateway | Decide after carrier quotes: LiveKit SIP / jambonz / FreeSWITCH (all pass licence) | — | Must support tenant-owned CLIs and BYO SIP trunks (TRAI 1601, A2P declaration). |
| VAD | **Silero VAD** (MIT) | — | Standard, CPU-cheap. |
| Turn detection | **Smart Turn v3** (BSD-2) | VAD + silence timeout | Avoids LiveKit-only turn-detector licence. Hindi accuracy to be measured. |
| STT | **IndicConformer-600M multilingual** (MIT) | Whisper large-v3-turbo via faster-whisper (MIT) | Purpose-built for Indian languages; Whisper as English-heavy and robustness baseline. |
| LLM | **Qwen3.5 small / Gemma 4 small** (Apache-2.0) — pick by benchmark | Sarvam-30B (Apache-2.0, MoE ~2.4B active) | Workflow code handles transactions, so a small model should suffice. Sarvam-30B is the Indic-quality bet if small models fail Hindi/Hinglish gates. |
| TTS | **Indic Parler-TTS** (Apache-2.0) | Kokoro-82M (Apache-2.0) as cost floor | Only shortlisted Indic TTS that is licence-clean today. Orpheus/Veena-class models revisited once licences clear. |
| LLM serving | **vLLM** | SGLang | Prefix caching for per-tenant system prompts. |
| STT/TTS serving | Python workers → Triton if batching pays | ONNX Runtime on CPU off-peak | |

## Excluded on licence

TEN VAD, F5-TTS official weights, Coqui XTTS-v2. Pending legal: IndicF5, Veena, svara-TTS,
IndicWhisper weights, IITM IndicTTS data.

## Biggest risks to this selection

1. **TTS quality/latency.** Indic Parler-TTS is ~0.9B and autoregressive; it may miss TTFB targets
   or sound less natural than commercial voices. If so, the choice is between a licence-cleared
   Orpheus-class model (more GPU per stream) and a hosted premium-voice tier priced separately.
2. **Hinglish STT.** IndicConformer's handling of English words inside Hindi speech is untested.
3. **Sarvam-30B footprint.** ~32B total parameters must sit in GPU memory even though only ~2.4B
   are active; that may push it onto A100/H100-class GPUs and break the cost budget.
4. **Serving maturity.** Qwen3.5 and Sarvam-30B needed nightly/forked runtimes in Dec 2026.

## What turns this from provisional to final

- Benchmarks in BENCHMARK_PLAN.md completed and results committed.
- All picks re-checked against licence TODO-L1 (LICENSE file hashes at pinned revisions).
- Cost per minute from UNIT_ECONOMICS.md within budget at measured concurrency.
