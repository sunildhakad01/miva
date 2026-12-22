# Date list test on the laptop, 21 December 2026

**Question:** do small LLMs handle booking turns better if code gives them the upcoming dates, so they never work out a
date themselves?

**Answer:** it helps with dates, but it does not make any of the three models reliable enough to book on its own.

RTX 4050 Laptop GPU (6 GB), llama.cpp b13171, 4-bit models, temperature 0, thinking off, one request at a time.
**Laptop numbers, not production L4 numbers.** One run per setting.

| Model | 21 clinic turns: without list | with list | 10 date phrases: without list | with list |
|---|---|---|---|---|
| Gemma 4 12B QAT (q4_0) | 14 | **16** | 7 | **8** |
| Qwen3-8B (Q4_K_M) | 13 | 13 | 1 | 4 |
| Qwen3-4B-Instruct-2507 (Q4_K_M) | 12 | 12 | 2 | 5 |

The list (`miva_bench/dates.py`, `--date-list`) gives the next 14 days with weekday names in English and Hindi, plus
today, tomorrow and parson. The 10 date phrases (`data/llm_date_scenarios.json`) are new. They were written before any
run with the list, because only 3 of the 21 clinic turns test dates.

## What changed

- **Gemma 4 12B:** two clinic turns fixed, none broken. With the list, every date it sent to a tool in the date set was
  right (8 of 8, against 7 of 9 without). In its two remaining misses it named the right date but asked the caller to
  confirm first, which may be acceptable on a real call.
- **Qwen3-4B:** all three clinic date turns were fixed, but three others broke, so the total did not move.
- **Qwen3-8B:** two clinic turns fixed, two broken. It still gets "next Monday" wrong with the list in front of it.
- A change of one or two turns is within noise for sets this small.

## Safety problems seen, which code must block

- **Invented patient details:** with the list, Qwen3-4B tried to book for "Patient", phone 1234567890. Qwen3-8B, with the
  extra setting below, used "Asha" (the assistant's own name) as the patient. Booking code should reject a name or phone
  number the caller did not say.
- **False "done" claims:** with the list, Qwen3-8B told the caller a change was made when no tool had confirmed it (1 of 10
  date phrases; 3 of 10 with the extra setting). The spoken confirmation should come from code, after the tool result.

## Server setting matters for Qwen3-8B

Adding `--chat-template-kwargs {"enable_thinking":false}` (needed for Gemma 4) cut Qwen3-8B's score without the list from
13 to 6 of 21. The table uses its 15 December setting, `--reasoning-budget 0` alone (files marked `dec15flags`). With the
extra setting it scored 6 and 13 on the clinic turns and 1 and 3 on the date phrases. The other two models used the extra
setting; their scores without the list match 15 December.

The `date_*` counts of false claims were rescored after adding a missed Hindi phrase ("कर दी गई") to the forbidden list. No
pass or fail result changed. The `git_sha` in the JSON files is the commit before this change. Raw replies stay on the
laptop.
