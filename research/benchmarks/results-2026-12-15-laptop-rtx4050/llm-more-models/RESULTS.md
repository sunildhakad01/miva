# More LLMs on the laptop, 15 December 2026

Same 21 scripted clinic turns as before. Scoring is the newer version (commit 2932161), which also counts
"invented availability": the model names a time that is not in the clinic's data, or answers a question that
needs a lookup without calling the lookup tool. All models are 4-bit GGUF files on llama.cpp b13171, with thinking
switched off and temperature 0.

**Hardware: RTX 4050 Laptop GPU (6 GB), 16 GB RAM, which was nearly full. These are laptop numbers, one request at
a time. They are not production L4 numbers.**

| Model (licence) | File | Passed | Right tool | Valid JSON | False "booked" | Invented availability | Generation speed* |
|---|---|---|---|---|---|---|---|
| Gemma 4 12B QAT (Apache-2.0) | q4_0, 6.5 GB | **14/21** | 81% | 100% | 0 | 2 | 6.5 tok/s, partly on CPU |
| Qwen3-8B (Apache-2.0) | Q4_K_M, 4.7 GB | 13/21 | 81% | 100% | 0 | 1 | 15 tok/s, partly on CPU |
| Qwen3-4B-Instruct-2507 (Apache-2.0) | Q4_K_M, 2.3 GB | 12/21 | 71% | 100% | 0 | 2 | **53 tok/s**, all on GPU |
| Gemma 4 E4B (Apache-2.0) | Q4_K_M, 4.6 GB | 11/21 | 52% | 95% | 0 | 5 | 43 tok/s |
| Ministral 3 8B 2512 (Apache-2.0) | Q4_K_M, 4.8 GB | 11/21 | 67% | 90% | 0 | 2 | 13 tok/s, partly on CPU |
| Qwen3.5-4B (Apache-2.0) | Q4_K_M, 2.6 GB | 10/21 | 52% | 95% | 0 | 4 | 49 tok/s, all on GPU |
| Qwen3.5-9B (Apache-2.0) | Q4_K_M, 5.3 GB | 10/21 | 48% | 86% | 0 | 4 | 11 tok/s, partly on CPU |
| Granite 4.2 8B (Apache-2.0) | Q4_K_M, 5.0 GB | 4/21 | 29% | 43% | 0 | 1 | 11 tok/s, partly on CPU |

\* Median generation speed from the llama.cpp log. llama.cpp's automatic fit put part of the bigger models on the CPU,
and RAM was almost full, so their speeds say little about the models themselves.

## What this shows

- **No model is ready to book appointments on its own.** The best, Gemma 4 12B, passed 14 of 21 turns. With 21 turns,
  a difference of one or two passes between models is within noise.
- **No model claimed a booking that had not happened** (0 false confirmations for all eight).
- **Almost every model fails the same turns:** turning "Saturday" or "next Monday" into a date (only Ministral got
  "next Monday" right), rescheduling (one pass in eight), and a Hinglish specialty search (zero passes). These look like
  workflow problems more than model problems. Computing dates in code and giving the model a list of the next 14 dates
  with weekdays should be tested before trying bigger models.
- **Thinking must be off.** With thinking on, Gemma 4 E4B wrote its reasoning into the reply and ran out of tokens, and
  Granite put everything into a hidden reasoning field. Both scored 0/21 until rerun with
  `--chat-template-kwargs {"enable_thinking":false}`. `--reasoning-budget 0` alone was not enough for them.
- Granite 4.2 8B often did not answer in the required JSON (43% valid) and is not worth pursuing for this task.

## Not tested

- Sarvam-30B and other models larger than about 12B: they do not fit in this laptop's 6 GB GPU plus 16 GB RAM.
- fp16 or 8-bit versions: 4-bit quantisation may cost some accuracy.

Raw turn-by-turn outputs and server logs stay on the laptop (`results/llm-v2`, `results/llm-logs`); only these
summaries are committed.
