# MIVA License Audit

Status: **Phase P1, first pass.** Audited 2026-12-14. Not legal advice. Items marked
**NEEDS-LEGAL** must be cleared by Indian counsel before production use.

## The gate

Every component must permit **commercial use in a hosted SaaS product that is resold to
third parties** (master prompt, Section 1, rule 3). MIVA hosts models and lets other
businesses (tenants) build and run their own agents on them. Two consequences:

1. Licences that only allow use "for your own benefit and your direct end users", or that
   forbid enabling third parties to build applications, **fail**, even if they say
   "commercial use allowed".
2. Licences whose restrictions must be passed down to recipients (acceptable-use policies)
   are **conditional**: MIVA's tenant terms must carry those restrictions.

## Verdict key

| Verdict | Meaning |
|---|---|
| PASS | Permissive (MIT, Apache-2.0, BSD). Only notice/attribution duties. |
| CONDITIONAL | Usable, with duties we must implement (attribution, AUP pass-through, framework lock-in). |
| NEEDS-LEGAL | Licence text is ambiguous or provenance is unclear. Not eligible until cleared. |
| FAIL | Non-commercial, research-only, or forbids the platform use case. Ineligible. |

## How each licence was checked

- **Code (GitHub):** the `LICENSE`/`COPYING` file was read directly from
  `raw.githubusercontent.com` on the default branch on 2026-12-14. Column "Text read" = `repo`.
- **Weights/datasets (Hugging Face):** the session could not reach `huggingface.co` directly.
  The licence was read from the Hugging Face API metadata (`cardData.license`) through a
  cached web fetch (copies dated Sep to Dec 2026). Column "Text read" = `HF meta`. For
  Apache/MIT this identifies a standard text; **before production, re-download the repo's
  LICENSE file at the pinned revision and store its hash** (tracked as TODO-L1).
- **Custom licences:** the licence page itself was read. Column = `licence page`.
- **Base-model inheritance:** a fine-tune does not escape its base model's licence. Where a
  card says "Apache-2.0" but the weights derive from Llama, the Llama licence is treated as
  governing.

---

## 1. Orchestration, media and telephony

| Component | Licence | Text read | Verdict | Notes |
|---|---|---|---|---|
| Pipecat (`pipecat-ai/pipecat`) | BSD-2-Clause | repo | PASS | Keep copyright notice. |
| LiveKit Agents (`livekit/agents`) | Apache-2.0 | repo | PASS | NOTICE file to be preserved. |
| LiveKit server (`livekit/livekit`) | Apache-2.0 | repo | PASS | |
| LiveKit SIP (`livekit/sip`) | Apache-2.0 | repo | PASS | |
| jambonz feature server | MIT | repo | PASS | Other jambonz repos to be checked individually if adopted. |
| drachtio server | MIT | repo | PASS | SIP signalling for jambonz. |
| FreeSWITCH | MPL-1.1 (Debian-format, multi-licence file) | repo | PASS | File-level copyleft only for modified FreeSWITCH files. |
| Asterisk | GPL-2.0 (with Sangoma alternatives) | repo | CONDITIONAL | Hosted use is fine. Any Asterisk module we write and ship to a customer premises must be GPL-2.0 compatible. Prefer not to distribute. |

## 2. Voice activity detection and turn-taking

| Component | Licence | Text read | Verdict | Notes |
|---|---|---|---|---|
| Silero VAD | MIT | repo | PASS | Code and bundled ONNX/JIT weights under the same MIT file. |
| Pipecat Smart Turn v3 (`pipecat-ai/smart-turn`, HF `pipecat-ai/smart-turn-v3`) | BSD-2-Clause | repo + HF meta | PASS | Semantic end-of-turn model; multilingual tag, Hindi quality unmeasured. |
| LiveKit turn detector (HF `livekit/turn-detector`) | LiveKit Model License (custom) | licence page | CONDITIONAL | Section 3: may not be used "on a standalone basis or with any frameworks other than LiveKit Agents", and outputs may not be used to improve non-LiveKit models. Usable only if MIVA runs on LiveKit Agents. |
| TEN VAD (`TEN-framework/ten-vad`) | Apache-2.0 **plus Agora conditions** | repo | **FAIL** | Condition 1: may not deploy "in a way that competes with Agora's offerings ... including ... enabling any third party to develop or deploy Applications". Condition 2: solely for "your benefit and the benefit of your direct End Users". A multi-tenant agent platform is exactly what this forbids. |

## 3. Speech-to-text (STT/ASR)

| Component | Licence | Text read | Verdict | Notes |
|---|---|---|---|---|
| AI4Bharat IndicConformer code (`AI4Bharat/IndicConformerASR`) | MIT | repo | PASS | |
| AI4Bharat `indic-conformer-600m-multilingual` weights | MIT | HF meta | PASS (TODO-L1) | 22 Indian languages. Gated "auto" (click-through). Trained on AI4Bharat corpora (IndicVoices etc., CC-BY-4.0): attribution in THIRD_PARTY_NOTICES. |
| OpenAI Whisper code | MIT | repo | PASS | |
| `openai/whisper-large-v3-turbo` weights | MIT | HF meta | PASS (TODO-L1) | |
| faster-whisper (CTranslate2 runtime) | MIT | repo | PASS | |
| whisper.cpp | MIT | repo | PASS | |
| AI4Bharat Vistaar / IndicWhisper code | MIT | repo | PASS (code) | **Weights licence not yet confirmed** → NEEDS-LEGAL until checked. |
| NVIDIA NeMo toolkit | Apache-2.0 | repo | PASS | Runtime for IndicConformer. |
| NVIDIA Canary-1B-v2 / Parakeet-TDT-0.6B-v3 | CC-BY-4.0 (per NVIDIA model cards) | not re-read | n/a | Licence would pass, but these cover European languages, not Hindi. Not shortlisted. |
| sherpa-onnx (streaming runtime) | Apache-2.0 | repo | PASS | |
| Community Hindi/Hinglish streaming Zipformer models on HF | varies | not read | NEEDS-LEGAL | Individual uploads; provenance of training data unknown. |

## 4. Text-to-speech (TTS)

| Component | Licence | Text read | Verdict | Notes |
|---|---|---|---|---|
| AI4Bharat Indic Parler-TTS (HF `ai4bharat/indic-parler-tts`) | Apache-2.0 | HF meta | PASS (TODO-L1) | Code (`huggingface/parler-tts`) Apache-2.0 (repo). Training data includes IITM IndicTTS; see dataset row below. Weights licence is what binds us. |
| AI4Bharat IndicF5 (HF `ai4bharat/IndicF5`) | MIT (card) | HF meta | **NEEDS-LEGAL** | Card says MIT. Architecture is F5-TTS, whose **official weights are CC-BY-NC-4.0**. Must confirm IndicF5 was trained from scratch and not initialised from the NC checkpoint. Also a voice-cloning model: reference voices need consent. |
| F5-TTS official weights (`SWivid/F5-TTS`) | **CC-BY-NC-4.0** | HF meta | **FAIL** | Code is MIT, weights are non-commercial. |
| Coqui XTTS-v2 | **Coqui Public Model License** | HF meta | **FAIL** | CPML is non-commercial. Coqui TTS code itself is MPL-2.0 (PASS) but this model is out. |
| Kokoro-82M (`hexgrad/kokoro`, HF `hexgrad/Kokoro-82M`) | Apache-2.0 | repo + HF meta | CONDITIONAL | Licence passes. Hindi G2P path relies on espeak-ng (GPL-3.0): fine for hosted use, do not distribute it in a customer-installed package. Hindi voice quality unmeasured. |
| Maya Research Veena (HF `maya-research/Veena`) | Apache-2.0 stated, but page also tagged "proprietary" | HF page | **NEEDS-LEGAL** | Inconsistent licence signals; Llama-style backbone with unnamed base. If derived from Llama 3.x weights, the Llama licence governs. Ask Maya Research in writing. |
| Canopy Orpheus code | Apache-2.0 | repo | PASS (code) | |
| Orpheus 3B weights (`canopylabs/orpheus-3b-0.1-ft`) | Card: Apache-2.0; **base: meta-llama/Llama-3.2-3B-Instruct** | HF meta | CONDITIONAL | Treat as Llama 3.2 Community License (see LLM section). |
| svara-TTS (Kenpath, Orpheus-based) | not stated in announcement | blog | NEEDS-LEGAL | Inherits Llama 3.2 terms via Orpheus; training data (SYSPIN, SPICOR, Rasa, IndicTTS) each has its own terms. |
| Resemble Chatterbox | MIT | repo | PASS (code) | Hindi support in the multilingual weights to be confirmed. |
| CosyVoice | Apache-2.0 | repo | PASS (code) | No Indian-language support known; not shortlisted. |
| Piper (`rhasspy/piper`, archived) | MIT | repo | PASS | Active fork `OHF-Voice/piper1-gpl` is **GPL-3.0** (hosted use OK, no distribution). Each voice has its own licence: check per voice. |
| Sesame CSM | Apache-2.0 | repo | PASS (code) | English-only; not shortlisted. |

## 5. LLMs

| Component | Licence | Text read | Verdict | Notes |
|---|---|---|---|---|
| Qwen3 (e.g. `Qwen/Qwen3-8B`) | Apache-2.0 | HF meta | PASS (TODO-L1) | |
| Qwen3.5 small (e.g. `Qwen/Qwen3.5-2B`) | Apache-2.0 | HF page | PASS (TODO-L1) | Hybrid Gated-DeltaNet + MoE; needed vLLM nightly at time of reading. |
| Gemma 4 | Apache-2.0 (Google, April 2026) | news + Google blog | PASS (TODO-L1) | Re-read the LICENSE file in the weights repo before use. |
| Gemma 3 and earlier | Gemma Terms of Use (last modified 2026-04-01) | licence page | CONDITIONAL, not preferred | Hosted API counts as "Distribution"; use restrictions must be passed down as "an enforceable provision"; "Google reserves the right to restrict (remotely or otherwise) usage". Prefer Gemma 4. |
| Llama 3.1 / 3.2 / 3.3 | Llama Community License + Acceptable Use Policy | repo (3.2 LICENSE + USE_POLICY) | CONDITIONAL | Must show "Built with Llama"; 700M-MAU clause (not relevant); AUP incorporated. AUP forbids "Representing that the use of Llama ... or outputs are human-generated" (aligns with our AI-disclosure rule) and unlicensed practice of medical professions. Tenant terms must carry the AUP. |
| Sarvam-M (`sarvamai/sarvam-m`) | Apache-2.0; base Mistral-Small-3.1-24B (Apache-2.0) | HF meta | PASS (TODO-L1) | 24B dense; heavy for the cost budget. |
| Sarvam-30B (`sarvamai/sarvam-30b`) | Apache-2.0 | HF page | PASS (TODO-L1) | MoE, ~2.4B active params; strong Indic focus. Serving needs custom vLLM fork or SGLang from source (Dec 2026). |
| Sarvam-105B | Apache-2.0 (per Sarvam/press) | press | PASS (TODO-L1) | Too large for the cost budget; not shortlisted. |
| Ultravox code | MIT | repo | PASS (code) | Weights built on Llama → CONDITIONAL if used. |

## 6. Serving and runtimes

| Component | Licence | Text read | Verdict |
|---|---|---|---|
| vLLM | Apache-2.0 | repo | PASS |
| SGLang | Apache-2.0 | repo | PASS |
| NVIDIA Triton Inference Server | BSD-3-Clause | repo | PASS |
| Hugging Face TGI | Apache-2.0 | repo | PASS |
| llama.cpp | MIT | repo | PASS |
| NVIDIA Riva / NIM containers | NVIDIA proprietary (AI Enterprise) | not read | Not evaluated: paid licence, outside the self-hosted open stack. |

## 7. Datasets (for evaluation and possible fine-tuning)

| Dataset | Licence | Text read | Verdict | Notes |
|---|---|---|---|---|
| AI4Bharat IndicVoices | CC-BY-4.0 | HF meta | PASS | Attribution required. Gated "auto". |
| AI4Bharat Rasa (TTS) | CC-BY-4.0 | HF meta | PASS | Attribution required. |
| IIT Madras Indic TTS database | IITM custom licence | licence PDF | **NEEDS-LEGAL** | §2.1 grants a "perpetual ... transferable, sub-licensable, royalty-free license" and lets licensees distribute derivative works, **but** §2.2 says third parties "shall not be allowed to further sell, lease, license". Unclear how that applies to a model trained on it and served as SaaS. Do not fine-tune on it until cleared. |
| Real call recordings / patient data | n/a | n/a | Never committed (rule 5); consent and DPDP apply. |

---

## Summary

- **Clear to use now (PASS):** Pipecat, LiveKit stack, Silero VAD, Smart Turn v3, IndicConformer,
  Whisper/faster-whisper, Indic Parler-TTS, Qwen3/Qwen3.5, Gemma 4, Sarvam-M/30B, vLLM, SGLang, Triton.
- **Use with duties (CONDITIONAL):** Llama-family weights (incl. Orpheus-derived TTS), Kokoro (espeak-ng GPL),
  LiveKit turn detector (LiveKit Agents only), Asterisk (GPL), Gemma 3 terms.
- **Blocked until cleared (NEEDS-LEGAL):** IndicF5, Veena, svara-TTS, IndicWhisper weights, IITM IndicTTS data,
  community Hinglish Zipformer uploads.
- **Ineligible (FAIL):** TEN VAD, F5-TTS official weights, Coqui XTTS-v2.

## Open TODOs

- **TODO-L1:** For every HF weight marked "HF meta", download `LICENSE`/`README.md` at the pinned commit,
  store SHA-256 and revision in this file. (Needs `huggingface.co` network access in the build environment.)
- **TODO-L2:** Email AI4Bharat (IndicF5 provenance) and Maya Research (Veena licence) for written confirmation.
- **TODO-L3:** Counsel review of the IITM IndicTTS licence §2.2 for trained-model SaaS use.
- **TODO-L4:** Draft tenant AUP that incorporates the Llama AUP (if any Llama-derived model ships).
- **TODO-L5:** Seed `THIRD_PARTY_NOTICES.md` (owned by the repo-skeleton work) from the PASS/CONDITIONAL rows.
