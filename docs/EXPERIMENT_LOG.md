# Experiment log

Append-only record of every benchmark, evaluation and training run. Follow
`.agents/skills/measurement-reporting/`. Never edit a past entry's results; add a correction
entry instead.

## Entry template

```markdown
### EXP-NNNN: <short title>

- Date:
- Owner (person or agent session):
- Question:
- Hardware: (GPU model and count, VRAM, CPU, RAM, provider, region)
- Software: (model name, exact version or commit, quantisation, serving engine and version)
- Data: (test set name, size, licence, how it was built)
- Command(s): (exact, reproducible)
- Raw output location: (object storage path with checksum; never Git for large files)
- Results: (measured numbers only, with units and sample sizes)
- Target comparison: (target vs. measured)
- Cost: (actual spend for the run)
- Conclusion and next step:
```

## Entries

None yet. No experiments have been run.
