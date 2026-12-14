# Laptop benchmark results, 15 December 2026

**Hardware:** NVIDIA RTX 4050 Laptop GPU (6 GB), Intel i7-12650HX, 16 GB RAM, Windows 11, driver 595.79, Python 3.11.9,
torch 2.14.1+cu126. **These are laptop numbers, one request at a time. They are not production L4 numbers and say
nothing about calls per GPU.**

## Speech-to-text (200 Hindi clips, IndicVoices `valid`, 18.6 minutes)

WER = share of words wrong, lower is better. "Phone" = simulated 8 kHz mu-law line.

| Model | WER clean | WER phone | CER clean | CER phone |
|---|---|---|---|---|
| IndicConformer 600M, CTC | **12.8%** | **13.2%** | 6.2% | 6.4% |
| Whisper large-v3-turbo, standard fallback decoding | 47.5% | 49.3% | 29.8% | 31.8% |
| Whisper large-v3-turbo, greedy (the kit's original setting) | 95.3% | 98.5% | 61.9% | 66.6% |

- The greedy Whisper figure is inflated: 13 very short clips (0.2-2.2 s) per condition fell into endless repeats and caused
  about 60% of its word errors. Use the fallback row for comparison.
- Whisper also loses points for writing digits ("8 9 7") where the reference has words. Leaving out digit outputs and
  `<unintelligible>` references, it is still at 46.4% clean / 47.9% phone, against 14.1% / 14.7% for IndicConformer.
- Caveat: IndicVoices and IndicConformer both come from AI4Bharat, so this test may favour IndicConformer. These are the
  first 200 clips of the split, not a random sample. Confirm on our own consented Hinglish recordings.
- Speed (processing time / audio time): IndicConformer 0.06 clean, 0.02 phone (clean runs first on each clip, so it
  probably absorbs GPU warm-up for new clip lengths); Whisper with fallback 0.17, measured separately on 40 clips.

## LLM tool-calling (21 scripted turns, Q4_K_M 4-bit, llama.cpp b13171, about 3.1-3.3 GB total GPU memory in use)

| Model | Passed | Right tool | Valid JSON | False "booked" claims | First token, median |
|---|---|---|---|---|---|
| Qwen3-4B-Instruct-2507 | **12/21 (57%)** | 71% | 100% | 0 | 0.05 s |
| Qwen3.5-4B | 11/21 (52%) | 52% | 95% | 0 | 0.15 s |

- Neither is good enough to book appointments as tested.
- Qwen3-4B: three weekday dates were one day early (Saturday, next Monday); it did not transfer an emergency or a request
  for a human; it asked for details instead of searching for a doctor.
- Qwen3.5-4B: twice told the caller a doctor was available without checking. The kit's `false_confirmations` count only
  looks for "booked"-type phrases, so it **does not catch invented availability**.
- 21 turns is a small test: a one-turn difference between the models is not meaningful. 4-bit results may differ from fp16.
- First-token times benefit from llama.cpp reusing the shared system prompt.

## Text-to-speech (18 clinic sentences, whole sentence generated before playback)

| Voice | Device | Median time per sentence | Slowest 5% | Processing / audio time |
|---|---|---|---|---|
| Kokoro hf_alpha | GPU | **0.71 s** | 1.45 s | 0.12 |
| Kokoro hm_omega | GPU | 0.73 s | 1.63 s | 0.11 |
| Kokoro hf_alpha | CPU | 5.30 s | 7.93 s | 0.82 |
| Kokoro hm_omega | CPU | 5.35 s | 7.99 s | 0.81 |
| Indic Parler-TTS Divya | GPU (fp32) | 9.53 s | 14.60 s | 1.37 |
| Indic Parler-TTS Rohit | GPU (fp32) | 8.70 s | 14.85 s | 1.41 |

- Parler is slower than real time on this laptop. Kokoro CPU timings were taken while a large download was running.
- **Voice quality:** after listening, the owner preferred Kokoro `hf_alpha` (14 Dec 2026). One listener's
  preference, not a formal MOS or pairwise test.

## Kit fixes made during this run

1. `tts_eval.py`: Kokoro silently used the CPU with onnxruntime-gpu on Windows; CUDA libraries are now preloaded.
2. `requirements-tts-parler.txt`: pinned `sentencepiece==0.2.0` (newer releases need protobuf 5+, Parler needs below 5).
3. `stt_eval.py`: new `--whisper-fallback` option. Notebook 01 now uses it too (changed after this run).
4. After this run, `llm_scoring.py` gained an `invented_availability` count: a turn that should have looked up
   a doctor or slots but answered without a tool call, or a clock time in the reply that appears in neither
   the caller's words nor any tool result. It also fails the turn. The LLM numbers above predate this check;
   re-run to get the count.

The `git_sha` in the JSON files is the commit before these fixes. Transcripts and audio are not committed.
