# MIVA GPU Benchmark Plan (needs spend approval)

Status: **Proposal. Nothing in this plan has been run.** Running it needs the owner's explicit
approval to spend money on GPU rental (master prompt, Section 1, rule 2).

**Update 2026-12-14 — free compute first.** The owner agreed to run accuracy checks and harness
testing on free Colab/Kaggle T4 GPUs and their own laptop first (kit in
[benchmarks/](benchmarks/README.md)), followed by **one short paid L4 run** to measure calls per
GPU. The L4 block below (≈ ₹2,300 incl. GST for 40 h) is the expected first paid step; its exact
scope and cost will be confirmed with the owner before anything is rented. The L40S/A100/H100
blocks are deferred until the L4 results are in.

## Goal

Replace every "target" and "vendor claim" in MODEL_COMPARISON.md and FINAL_MODEL_SELECTION.md
with measured numbers, above all **concurrent calls per GPU at target P95 latency** for each
candidate stack and GPU type. These feed the cost model (research/UNIT_ECONOMICS.md).

## Candidates under test

| Stage | Candidates |
|---|---|
| STT | IndicConformer-600M (NeMo, fp16; and ONNX int8 on CPU), Whisper large-v3-turbo (faster-whisper int8/fp16) |
| LLM | Qwen3.5 small (2B/4B/9B as available), Qwen3-4B/8B, Gemma 4 small, Sarvam-30B (MoE) — all on vLLM/SGLang, fp8 or AWQ where supported |
| TTS | Indic Parler-TTS, Kokoro-82M (Hindi voices) |
| VAD/turn | Silero VAD, Smart Turn v3 (CPU) |

Licence-pending models (IndicF5, Veena, svara-TTS) are excluded until cleared.

## Datasets (licence-clean, no patient data)

- STT: IndicVoices Hindi test split (CC-BY-4.0), resampled to 8 kHz μ-law to mimic telephony;
  plus ~200 synthetic Hinglish appointment utterances recorded by team members with consent.
- LLM: 100 scripted appointment conversations (booking, reschedule, cancel, unknown doctor,
  off-topic, abusive caller) with expected tool calls.
- TTS: 300 sentences: dates, times, phone numbers, doctor names, English medical terms in Hinglish.

## Metrics

| Metric | Method |
|---|---|
| STT WER/CER (Hindi, Hinglish) | Normalised Devanagari + Latin; report both scripts |
| STT final-transcript latency | End of speech (VAD) → final text, P50/P95 |
| LLM TTFT and tokens/s under load | vLLM benchmark client with realistic prompt lengths (system prompt + tools + 6 turns) |
| LLM task success | % of scripted conversations with correct tool calls and no false confirmations |
| TTS TTFB and real-time factor | Text in → first audio chunk; total synth time / audio duration |
| TTS quality | Blind pairwise preference by ≥ 5 native Hindi listeners on telephone-band audio |
| **Concurrency per GPU** | Ramp simulated calls (real duty cycle: user speaks ~50%, agent ~40%) until any P95 latency target is breached |
| End-to-end voice-to-voice latency | Simulated call through the Pipecat pipeline, P50/P95 |

Latency targets: use the quality gates in master prompt Section 9. Until those are confirmed,
working placeholders are STT final ≤ 300 ms, LLM TTFT ≤ 400 ms, TTS TTFB ≤ 250 ms,
voice-to-voice P95 ≤ 1.2 s (placeholders, not commitments).

## GPU hours and estimated cost

Prices: E2E Networks (India-hosted) on-demand list prices read 2026-12-14, excluding 18% GST.
These are **estimates** for approval, not invoices.

| GPU | ₹/hour (list) | Hours | What runs there | Est. cost (₹) |
|---|---|---|---|---|
| NVIDIA L4 24 GB | 49 | 40 | STT + small-LLM + Kokoro co-located; cheapest-stack concurrency | 1,960 |
| NVIDIA L40S 48 GB | 102 | 30 | Full stack co-located; Indic Parler-TTS under load | 3,060 |
| NVIDIA A100 80 GB | 189 | 20 | Sarvam-30B and 8–9B LLMs; split-service layout | 3,780 |
| NVIDIA H100 80 GB | 379.05 | 12 | Upper-bound reference; only if L4/L40S miss targets | 4,549 |
| **Subtotal** | | **102 h** | | **13,349** |
| GST 18% | | | | 2,403 |
| **Total (estimate)** | | | | **≈ ₹15,750** |

Spot instances (A100 80 GB at ₹66/h, H100 at ₹70/h listed) could cut cost but may be pre-empted
mid-run; useful for quality runs, not for latency runs.

Hours include setup (~25%), but assume scripts are ready and tested on CPU first. The H100
block is optional; without it the total is about ₹10,380 incl. GST.

## Order of work

1. (No spend) Build the benchmark harness and run it on CPU with tiny models to prove it works.
2. L4: cheapest stack (IndicConformer + Qwen3.5 small + Kokoro). If it meets gates, this is the
   cost floor.
3. L40S: same plus Indic Parler-TTS and 8–9B LLMs.
4. A100: Sarvam-30B and Gemma 4 / Qwen3-8B quality vs. cost.
5. H100 only if needed.
6. Publish raw results (CSV) under `research/benchmarks/` with hardware, versions and commit SHAs.

## Approval requested

Approve up to **₹16,000 incl. GST** (≈102 GPU-hours on E2E Networks, India) for P1 benchmarks,
or approve the L4 + L40S blocks only (≈ ₹5,900 incl. GST) as a first step. An E2E account and
billing method are also needed; no account has been created.
