# MIVA Model and Component Comparison

Status: **Phase P1, desk research only.** Updated 2026-12-14.

> **No number in this file is a MIVA measurement.** Nothing has been benchmarked on GPUs yet.
> Figures in quotes are vendor or model-card claims and are labelled as such. Concurrency,
> latency and quality for MIVA's workload will come from the runs in
> [BENCHMARK_PLAN.md](BENCHMARK_PLAN.md).

Only components that pass or conditionally pass [LICENSE_AUDIT.md](LICENSE_AUDIT.md) are
shortlisted. Failed components are listed at the end for the record.

## Selection criteria (in priority order)

1. Licence gate (hard).
2. Hindi, English and Hinglish (code-mixed) quality on telephone audio (8 kHz, noisy).
3. Latency fit for a real-time voice loop (streaming or low time-to-first-output).
4. Cost: GPU memory and compute per concurrent call (drives the ≤ ₹0.40/min inference budget).
5. Operational maturity: serving support in vLLM/SGLang/Triton/ONNX, active maintenance.
6. Path to more Indian languages.

---

## 1. Orchestration framework

| Option | Licence | Strengths | Weaknesses | Fit |
|---|---|---|---|---|
| **Pipecat** | BSD-2 | Python pipeline of frames; many STT/TTS/LLM services and transports (WebRTC, WebSocket, SIP via Daily/Twilio/Plivo/Exotel serializers); Smart Turn integration; easy to plug in self-hosted models. | Scaling and dispatch across workers is ours to build; no built-in SIP server. | **Shortlist (primary)** |
| **LiveKit Agents** | Apache-2.0 | Worker dispatch and load-balancing built in; LiveKit SIP for PSTN; WebRTC media server; turn detector model (LiveKit-only licence). | More moving parts (LiveKit server, Redis, SIP); turn-detector licence ties us to the framework. | **Shortlist (alternative)** |
| jambonz + custom agent | MIT | Full SIP/telephony platform, carrier-friendly. | We'd write the agent loop ourselves; smaller community. | Telephony layer candidate, not agent framework |

Recommendation for P2 prototype: **Pipecat** for the agent loop, with telephony via a SIP
gateway (LiveKit SIP, jambonz, or FreeSWITCH) to be decided after carrier quotes. Both
frameworks pass the licence gate, so this can be revisited cheaply.

## 2. VAD and turn detection

| Option | Licence | Notes | Fit |
|---|---|---|---|
| **Silero VAD** | MIT | CPU, ~1 ms per 30 ms frame class (vendor claim); de facto default in Pipecat/LiveKit. | **Shortlist** |
| **Smart Turn v3** | BSD-2 | Semantic end-of-turn on audio; multilingual. Hindi/Hinglish accuracy unknown → must test. | **Shortlist** |
| LiveKit turn detector | LiveKit-only | Only if we choose LiveKit Agents. | Conditional |
| TEN VAD | FAIL | Agora platform clause. | Excluded |

## 3. Speech-to-text

| Option | Licence | Languages | Streaming | Size | Notes | Fit |
|---|---|---|---|---|---|---|
| **IndicConformer 600M multilingual** (AI4Bharat) | MIT | 22 Indian languages (Hindi incl.) | Not native streaming; chunked/segment decoding after VAD | 600M | Built on IndicVoices; CTC + RNNT heads per language; NeMo runtime. Hinglish (English words in Devanagari/Latin) handling must be tested. | **Shortlist (primary)** |
| **Whisper large-v3-turbo** (+ faster-whisper) | MIT | 99 languages incl. Hindi | Segment-based | ~0.8B | Mature runtime; known to hallucinate on silence and to translate/transliterate Hinglish unpredictably. Good English. | **Shortlist (baseline)** |
| IndicWhisper (Vistaar) | code MIT, weights unclear | Indian languages | Segment | — | Blocked until weights licence confirmed. | Pending |
| Community Hinglish streaming Zipformer (sherpa-onnx) | unknown | Hindi/Hinglish | True streaming | small | Attractive for latency and CPU cost; provenance unknown. | Pending (legal) |
| Hosted APIs (Sarvam Saarika/Saaras, Google, Deepgram) | commercial ToS | — | Yes | — | Not self-hosted; fallback only if self-hosted STT misses quality gates. Price per minute must be added to the cost model before use. | Fallback |

Key unknowns to measure: WER/CER on 8 kHz telephone Hindi and Hinglish; latency from end of
speech to final transcript; concurrent streams per GPU (and whether CPU int8 is viable for STT).

## 4. LLM

Voice agents need fast time-to-first-token (TTFT), reliable tool calling (JSON), Hindi/Hinglish
fluency, and short outputs. Smaller active-parameter counts drive concurrency per GPU.

| Option | Licence | Size (total / active) | Indic strength | Tool calling | Serving | Fit |
|---|---|---|---|---|---|---|
| **Qwen3.5 small (2B–9B)** | Apache-2.0 | 0.8B–9B | Claims 201 languages; Hindi quality untested | Yes (Qwen tool format) | vLLM (nightly at time of reading) | **Shortlist** |
| **Qwen3-8B / Qwen3-4B** | Apache-2.0 | dense | Moderate | Yes | vLLM, SGLang stable | **Shortlist (stable baseline)** |
| **Gemma 4 (small sizes)** | Apache-2.0 | — | Good multilingual reputation; untested here | Yes | vLLM | **Shortlist** |
| **Sarvam-30B** | Apache-2.0 | ~32B / ~2.4B active (MoE, 128 experts, top-6) | Built for 22 Indian languages (vendor claim) | To test | Custom vLLM fork or SGLang from source (Dec 2026) | **Shortlist (Indic quality bet)** — memory footprint of 32B weights on one GPU is the cost risk |
| Sarvam-M | Apache-2.0 | 24B dense | Good Indic (vendor claim) | Yes | vLLM | Reserve: heavy |
| Llama 3.x 8B | Llama licence | 8B dense | Moderate | Yes | vLLM | Conditional; no advantage over Apache options |
| Hosted API LLMs | commercial | — | — | — | — | Fallback for complex flows only; per-token cost into the cost model |

Design note: transactions run through deterministic workflow code (master prompt 3.1), so
the LLM mostly does intent/slot extraction and phrasing. That favours the **smallest model
that passes the task-success gate**, which is why 2B–9B class models lead the shortlist.

## 5. Text-to-speech

| Option | Licence | Languages | Streaming / TTFB | Size | Notes | Fit |
|---|---|---|---|---|---|---|
| **Indic Parler-TTS** (AI4Bharat) | Apache-2.0 | 20+ Indian languages + English | Autoregressive; streaming possible via Parler streamer; TTFB unmeasured | ~0.9B | Voice controlled by text description and named speakers; consistency across turns must be tested. | **Shortlist** |
| **Kokoro-82M** | Apache-2.0 (+ espeak-ng GPL at runtime) | English strong; Hindi voices exist | Very fast, small (82M) | 82M | Cheapest by far; Hindi naturalness and Hinglish handling unknown. | **Shortlist (cost floor)** |
| Orpheus-based Indic TTS (svara-TTS, Veena) | Llama-derived / unclear | Hindi + others | Veena claims "<80 ms on H100" (vendor claim, unverified) | 3B | Good expressiveness reputation, but licences need clearing; 3B LLM-style TTS costs more GPU per stream. | Pending (legal) |
| IndicF5 | MIT card, provenance unclear | 11 Indian languages | Non-streaming flow-matching; needs reference audio | ~0.3B | Voice cloning; consent and provenance issues. | Pending (legal) |
| Hosted (Sarvam Bulbul, ElevenLabs, Google) | commercial | — | — | — | Fallback/premium voice tier; price into cost model. | Fallback |

Key unknowns to measure: MOS / pairwise preference with native Hindi raters on telephone-band
audio; TTFB; real-time factor and streams per GPU; pronunciation of numbers, dates, doctor names,
English medical terms in Hinglish. AI4Bharat's 2026 pairwise TTS study (arXiv 2604.21481,
120K+ comparisons) and its `SpeechArenaBench` dataset are a ready-made evaluation reference.

## 6. Serving

| Layer | Choice | Licence | Why |
|---|---|---|---|
| LLM | **vLLM** (SGLang as alternative, required for Sarvam-30B today) | Apache-2.0 | Continuous batching, prefix caching (system prompts per tenant), OpenAI-compatible API. |
| STT / TTS | **Triton** or plain Python workers (NeMo / PyTorch / ONNX Runtime) | BSD-3 / Apache / MIT | Dynamic batching across calls; start with simple workers and move to Triton if batching gains justify it. |
| CPU fallbacks | ONNX Runtime, sherpa-onnx, llama.cpp | MIT/Apache | For scale-to-near-zero off-peak and dev machines. |

## 7. Excluded on licence

TEN VAD, F5-TTS official weights, Coqui XTTS-v2 (see LICENSE_AUDIT.md for the clauses).

## Sources

- Licence files and metadata: see LICENSE_AUDIT.md.
- Sarvam-30B model card: https://huggingface.co/sarvamai/sarvam-30b
- Qwen3.5-2B model card: https://huggingface.co/Qwen/Qwen3.5-2B
- Gemma 4 licence change: https://opensource.googleblog.com/2026/03/gemma-4-expanding-the-gemmaverse-with-apache-20.html
- Veena model card: https://huggingface.co/maya-research/Veena
- svara-TTS announcement: https://huggingface.co/blog/kenpath/svara-tts-open-multilingual-speech-for-india
- Indic TTS preference study: https://huggingface.co/papers/2604.21481
