# MIVA cost model

Per-minute cost model for MIVA. Python 3.10+ standard library only. The write-up and generated tables are in [research/UNIT_ECONOMICS.md](../../research/UNIT_ECONOMICS.md).

| File | Purpose |
|---|---|
| `inputs.py` | Every price and assumption, each labelled quoted / estimated / measured with source and date |
| `model.py` | Demand (hourly Poisson concurrency), GPU strategies, CPU, storage, telephony, break-even |
| `report.py` | Markdown tables, CSV export, and `--update-doc` to refresh the research doc |
| `test_model.py` | Unit tests |

Run from the repository root:

```bash
python3 -m scripts.cost_model.report                  # print tables
python3 -m scripts.cost_model.report --csv rows.csv   # every scenario as CSV
python3 -m scripts.cost_model.report --update-doc     # refresh research/UNIT_ECONOMICS.md
python3 -m unittest scripts.cost_model.test_model -v
```

Quick what-if in Python:

```python
from scripts.cost_model import model as M

c = M.cost("e2e_l4", 200_000, 2.5, cpg_override=6)  # measured 6 calls/GPU, say
print(c.per_min("total"), c.gpu.utilization)
```

When a load test produces a real calls-per-GPU figure, put it in `CALLS_PER_GPU` in `inputs.py`, change the label to `measured`, and rerun `--update-doc`.
