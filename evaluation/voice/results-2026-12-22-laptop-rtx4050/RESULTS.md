# Spoken booking calls on the owner's laptop, 22 December 2026

**Question:** how does the PR 5 pilot build do on spoken calls through its real voice path:
IndicConformer, then Gemma 4 12B (Qwen3-8B as backup), then Kokoro `hf_alpha`?

**Answer:** not ready. On the build as it is, 0 of 9 calls booked. The speech recogniser was
mostly accurate, but the booking code did not understand what it wrote. After a small fix, 5 of
those 9 calls booked correctly. On 3 new calls written before the fix, 0 of 3 booked. No call
booked a wrong appointment, and no call claimed a booking the backend had not confirmed. Neither
LLM fits beside the speech models on a 6 GB laptop GPU. With either one switched on, the agent took
7 to 11 seconds to answer, and the LLM almost never replied within its 4-second limit.

**Laptop RTX 4050 numbers, not production L4 numbers.** One run per setting, 9 to 12 calls each.

## Setup

- Hardware: RTX 4050 Laptop GPU (6 GB, driver 595.79), Intel i7-12650HX, 15.7 GB RAM. Only
  0.3 to 2.5 GB of RAM was free during the runs, because the owner's other programs were open.
- Software: branch `claude/project-thread-h0fs8k` at `eb2901f` (PR 5), and this branch. Python 3.11.9
  (the project asks for 3.12; all 158 tests pass on 3.11), onnxruntime-gpu 1.24.1, torch
  2.14.1+cu126, llama.cpp b13171. Gemma 4 12B QAT q4_0 and Qwen3-8B Q4_K_M, 4-bit. The mock
  backend ran on a local PostgreSQL 18.
- STT and TTS both ran on the GPU (CUDA provider, checked at start-up).
- Path: `evaluation/voice/run_calls.py` streams 16 kHz audio into the gateway's browser call
  WebSocket (`/v1/browser-call`), in real time, 20 ms per frame, as the browser test page does.
  Audio is clean 16 kHz, not 8 kHz phone audio.
- Callers: the synthetic callers' lines (`evaluation/voice/calls.py`) were spoken by Indic
  Parler-TTS (Apache-2.0), a different engine from MIVA's voice, using 6 voices. **No real person
  spoke.** Real callers have accents, noise and pauses that this test does not cover.
- The caller answers whatever the agent last asked. It says no to a read-back with a wrong doctor,
  date, time or phone number, and hangs up after saying the same thing three times or when offered
  a transfer to staff.
- Commands: `make_caller_audio.py OUT_DIR` (in the Parler environment), then for each setting
  `serve.py` (the real gateway plus timing logs) and
  `run_calls.py --audio ... --label ... --llm-log ... --db ... --out ...`.
- Cost: nothing. Raw audio stays on the laptop; the JSON files here hold transcripts and timings.

## Results

| Build | LLM | Calls booked correctly | Wrong bookings | Agent's reply time after the caller stops, median / P95 |
|---|---|---|---|---|
| PR 5 as it is | none | 0 of 9 | 0 | 1.2 s / 2.5 s |
| PR 5 as it is | Qwen3-8B | 0 of 9 | 0 | 7.4 s / 14.0 s |
| PR 5 as it is | Gemma 4 12B | 0 of 9 | 0 | 12.1 s / 19.6 s |
| With the fix below | none | 5 of 9 (main set), 0 of 3 (new calls) | 0 | 1.9 s / 3.4 s |

The reply time is the gap the caller hears: from the end of their last word to the agent's first
audio. It includes the 600 ms silence the gateway waits for before it ends a turn. It leaves out
phone network delay.

Server-side times for each turn, median / P95, in milliseconds:

| Build | LLM | STT | Workflow (incl. LLM) | TTS first audio | End of turn to first audio |
|---|---|---|---|---|---|
| As it is | none | 359 / 429 | 1 / 281 | 249 / 1304 | 664 / 1904 |
| As it is | Qwen3-8B | 458 / 2392 | 4038 / 4343 | 2082 / 9939 | 7426 / 15670 |
| As it is | Gemma 4 12B | 2805 / 12619 | 4078 / 4428 | 2992 / 19626 | 11154 / 28181 |
| Fixed | none | 792 / 1179 | 2 / 288 | 467 / 2395 | 1402 / 2721 |

- **LLM:** Qwen3-8B answered within the gateway's 4-second limit 1 time in 44 (in 3.4 s). Gemma 4
  12B answered 0 times in 40. With the speech models loaded, 5.3 to 5.8 GB of the 6 GB GPU was in use (other programs
  included), so almost all of the LLM ran on the CPU, with little free RAM. With Gemma on, two calls never
  even got their greeting within 30 seconds, and speech recognition slowed down too. The code drops
  an LLM answer that is late, so the LLM never changed a booking. It only added delay.
- **STT and TTS times vary between runs.** In the fixed run, STT was about twice as slow (792 ms
  median against 359 ms), with no LLM in either run. The likely cause is memory pressure from
  other programs, but this was not checked. TTS first audio has a long tail, because the first
  sentence is sometimes long.
- **Speech recognition:** word error rate against the script, in Devanagari, was 8.6% (Hindi),
  10.6% (Hinglish) and 33.6% (English, written in Devanagari) in the fixed run. English words come
  out in Devanagari because the gateway always decodes as Hindi. Errors that broke calls:
  - repeated digits lose one ("एक एक एक एक एक" heard as four), so 2 calls got a 9-digit or wrong
    number. The read-back caught the wrong number every time, but the caller could not fix it;
  - English words spelled in new ways: "एयट्ट" (eight), "तेन" (ten), "ट्वेल्थ" (twelve), "तुमर"
    (tomorrow), "थर्जे" or "फर्जे" (Thursday), "वंडे" (Monday).

## The fix (separate commit)

`services/orchestrator/miva_orchestrator/spoken_english.py` maps English words that the Hindi STT
writes in Devanagari back to English (numbers, days, times of day, yes/no, booking words), plus two
Hindi spellings of "five" that the STT produced. When most of a sentence is English, the reply is
in English. English "five thirty" style times are also parsed now. The tests in
`tests/unit/test_spoken_english.py` use sentences heard in this run.

This is a word list fitted to the 9 calls it was built from. It took those calls from 0 to 5 of 9,
but the 3 calls written before the fix still failed (0 of 3), each on a spelling the list did not
have. **Word lists will not keep up with STT spellings.** Options to try next, none measured:
decode English callers with an English model, match words by sound rather than spelling, or run the
LLM on a GPU where it fits (it was the planned gap-filler).

## Other findings

- The gateway closes a voice call with an error when the browser hangs up first: `session.close()`
  sends the summary on a closed WebSocket (`WebSocketDisconnect` in the log). The call summary and
  its timings are lost. `serve.py` logs them separately for this test.
- On Windows, `time.monotonic()` ticks only every 15 to 16 ms, so the voice session timings could read
  0 and a voice session test failed on the laptop. This branch switches it to `time.perf_counter()`.
- Every booking was read back, with the phone number digit by digit, before it was made. Fees,
  holidays, rescheduling and cancelling were not part of this test.

## Files

- `*_summary.json`: totals for each run. `*_calls.json`: every turn (what the agent said, what the
  STT heard, timings, the backend rows), plus the LLM log for that run.
- Run labels: `asbuilt_*` is PR 5 unchanged (9 calls), `fixed_nollm` is this branch (12 calls).
