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
| STT | **IndicConformer-600M multilingual** (MIT) | Whisper large-v3-turbo (MIT) | Laptop test on 200 IndicVoices Hindi clips: WER 12.8% clean / 13.2% phone vs 47.5% / 49.3% for Whisper (same-source caveat: both from AI4Bharat). Hinglish still to test on our own recordings. |
| LLM | **Gemma 4 12B** (Apache-2.0) — leading candidate, not yet passing | Qwen3-8B (Apache-2.0); Sarvam-30B (Apache-2.0, MoE ~2.4B active) as the Indic-quality bet | Best of eight small models on the laptop test (14/21 turns, 4-bit), but no model passes yet. Move date arithmetic into workflow code and re-test before choosing. |
| TTS | **Kokoro-82M, voice `hf_alpha`** (Apache-2.0) | Indic Parler-TTS (Apache-2.0) | Owner's listening preference (14 Dec 2026, laptop samples; one listener, not a formal MOS). Also far faster: ~0.7 s per sentence on a laptop GPU vs 8.7–9.5 s for Parler (single request, not production). Orpheus/Veena-class models revisited once licences clear. |
| LLM serving | **vLLM** | SGLang | Prefix caching for per-tenant system prompts. |
| STT/TTS serving | Python workers → Triton if batching pays | ONNX Runtime on CPU off-peak | |

## Evidence so far

- Laptop RTX 4050 results, single request: `research/benchmarks/results-2026-12-15-laptop-rtx4050/RESULTS.md`.
- LLM (laptop, 4-bit, thinking off, 21 turns; `results-2026-12-15-laptop-rtx4050/llm-more-models/RESULTS.md`):
  Gemma 4 12B QAT 14, Qwen3-8B 13, Qwen3-4B 12, Gemma 4 E4B 11, Ministral 3 8B 11, Qwen3.5-4B 10,
  Qwen3.5-9B 10, Granite 4.2 8B 4. No false "booked" claims. Common failures: weekday-to-date conversion,
  rescheduling, Hinglish specialty search. Implication: compute dates in deterministic workflow code and
  pass them to the model, rather than asking the model to do calendar maths. A one-turn gap is not
  meaningful at this test size; none of these is a production L4 measurement.
- TTS voice: owner preferred Kokoro `hf_alpha` after listening (informal; a multi-listener test is still needed).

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
