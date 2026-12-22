---
name: measurement-reporting
description: Rules for reporting benchmark, latency, cost and quality numbers honestly. Use whenever you write a number that describes MIVA's performance or cost.
---

# Measurement reporting

Never fabricate. A number is **measured** only if you ran it, on named hardware, and kept the
raw output. Everything else is an **estimate** or a **target** and is labelled that way.

## For every measured number, record

- Hardware: GPU model and count, VRAM, CPU, RAM, provider and region.
- Software: model and exact version or commit, quantisation, serving engine and version,
  relevant flags (batch size, max concurrency, context length).
- Data: test set, size, how it was built, licence.
- The exact command, and where the raw output lives (object storage path plus checksum).
- Sample size and spread: median and P95 for latency, not just a mean.
- The actual money spent on the run.

Log it in `docs/EXPERIMENT_LOG.md` first, then summarise in the relevant `research/` report.

## Presenting results

- Put measured and target side by side: `Median end-of-turn to first audio: 840 ms measured
  (target < 1 s)`.
- Label derived figures: `Cost per minute (estimate, from measured 18 calls/GPU and list price)`.
- Report failures and negative results with the same care as wins.
- Never round a failing number into a passing one, and never drop outliers without saying so.

## Key metrics for MIVA

Concurrent calls per GPU at target P95 latency; GPU duty cycle across a day; end-of-turn to
first audio (median, P95); barge-in reaction; WER and CER (including code-mixed, names,
numbers, 8 kHz); TTS time-to-first-audio and streams per GPU; tool-call schema validity;
workflow task success; cost per billed minute and per successful outcome.
