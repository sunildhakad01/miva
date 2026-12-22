"""Print the cost tables used in research/UNIT_ECONOMICS.md as Markdown.

Run from the repository root:

    python3 -m scripts.cost_model.report            # all tables
    python3 -m scripts.cost_model.report --csv out.csv   # also write every row as CSV
    python3 -m scripts.cost_model.report --update-doc    # refresh research/UNIT_ECONOMICS.md
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import io
import os
import sys

from . import inputs as I
from . import model as M

SHORTLIST = [
    "e2e_l4",
    "e2e_l40s",
    "e2e_h100",
    "yotta_l40s_cluster",
    "gcp_l4_mumbai",
    "aws_l4_mumbai_spot",
    "runpod_l4_serverless",
    "vast_4090_median",
]

# Draft price ladder: name, INR per minute (all-in incl. telephony),
# minimum monthly commitment in INR. Costs are pooled across tenants, so margin
# depends on total platform volume, not on one tenant's volume.
PRICE_LADDER = [
    ("Starter (pay as you go)", 3.00, 0),
    ("Growth", 2.60, 25_000),
    ("Scale", 2.25, 1_50_000),
    ("Enterprise (committed, 2+ lakh min)", 1.90, 4_00_000),
]
LADDER_CHECKS = [  # (platform min/month, calls/GPU case, avg call min)
    (100_000, "mid", 1.5),
    (100_000, "low", 1.5),
    (1_000_000, "mid", 1.5),
    (1_000_000, "low", 1.5),
]
LADDER_GPU = "e2e_l4"  # India-resident default for margin checks

OUTCOME_RATES = [  # (outcome, success rate per connected call) - estimated
    ("Appointment booked (inbound)", 0.60),
    ("Payment promised (outbound reminder)", 0.30),
    ("Lead qualified (outbound)", 0.10),
]


def inr(x: float, d: int = 2) -> str:
    return f"₹{x:,.{d}f}"


def vol(v: float) -> str:
    # Indian digit grouping for readability: 1,00,000 and 10,00,000
    s = f"{int(v)}"
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join([*parts, tail])


def table(headers: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out)


def gpu_offers_table() -> str:
    rows = []
    for o in I.GPU_OFFERS:
        rows.append(
            [
                o.provider,
                o.gpu,
                inr(o.price_inr_per_hour),
                o.billing,
                "yes" if o.india_residency else "no",
                o.label,
                o.as_of,
                f"[link]({o.source})",
            ]
        )
    return table(
        ["Provider", "GPU", "₹/GPU-hour", "Billing", "India residency", "Label", "As of", "Source"],
        rows,
    )


def telephony_table() -> str:
    rows = []
    for t in I.TELEPHONY_OFFERS:
        eff = [
            t.inr_per_min * M.billed_minutes_per_call(d, t.pulse_seconds) / d
            for d in I.CALL_DURATIONS
        ]
        rows.append(
            [
                t.provider,
                inr(t.inr_per_min),
                f"{t.pulse_seconds} s",
                inr(t.number_inr_month, 0),
                inr(eff[0]),
                inr(eff[1]),
                t.label,
                t.as_of,
                f"[link]({t.source})",
            ]
        )
    return table(
        [
            "Provider",
            "Rate ₹/min",
            "Pulse",
            "Number ₹/month",
            "Effective ₹/min at 1.5-min calls",
            "at 4-min calls",
            "Label",
            "As of",
            "Source",
        ],
        rows,
    )


def headline_table(avg_call: float, case: str = "mid") -> str:
    rows = []
    for key in SHORTLIST:
        o = M.gpu_offer(key)
        for v in I.VOLUMES:
            c = M.cost(key, v, avg_call, case)
            rows.append(
                [
                    o.name,
                    vol(v),
                    c.gpu.strategy,
                    f"{c.gpu.peak_gpus}",
                    f"{c.gpu.utilization:.0%}",
                    inr(c.per_min("gpu")),
                    inr(c.per_min("cpu") + c.per_min("storage")),
                    inr(c.per_min("telephony")),
                    inr(c.per_min("variable")),
                    inr(c.per_min("fixed")),
                    inr(c.per_min("total")),
                ]
            )
    return table(
        [
            "GPU offer",
            "Min/month",
            "Strategy",
            "Peak GPUs",
            "GPU util.",
            "GPU ₹/min",
            "CPU+storage ₹/min",
            "Telephony ₹/min",
            "Variable COGS ₹/min",
            "Fixed platform ₹/min",
            "Total ₹/min",
        ],
        rows,
    )


def all_offers_table(avg_call: float, case: str = "mid") -> str:
    rows = []
    for o in I.GPU_OFFERS:
        cells = [o.name, "yes" if o.india_residency else "no"]
        for v in I.VOLUMES:
            c = M.cost(o.key, v, avg_call, case)
            cells.append(f"{inr(c.per_min('total'))} ({inr(c.per_min('gpu'))})")
        rows.append(cells)
    return table(["GPU offer", "India"] + [f"{vol(v)} min" for v in I.VOLUMES], rows)


def sensitivity_grid(offer_key: str) -> str:
    o = M.gpu_offer(offer_key)
    fam = I.gpu_family(o.gpu)
    cpgs = sorted(
        {1, 2, 4, 6, 8, 10, 14, 18, 25, 30, 45, 70}
        & set(range(1, int(I.CALLS_PER_GPU[fam]["high"] * 1.5) + 1))
        | {int(I.CALLS_PER_GPU[fam][k]) for k in ("low", "mid", "high")}
    )
    utils = [0.2, 0.35, 0.5, 0.65, 0.8]
    rows = [
        [str(c)] + [inr(M.gpu_inr_per_min_simple(o.price_inr_per_hour, c, u)) for u in utils]
        for c in cpgs
    ]
    return table(["Calls/GPU \\ utilization"] + [f"{u:.0%}" for u in utils], rows)


def cpg_sensitivity(volume: float, avg_call: float) -> str:
    rows = []
    for key in SHORTLIST:
        o = M.gpu_offer(key)
        cells = [o.name]
        for case in ("low", "mid", "high"):
            c = M.cost(key, volume, avg_call, case)
            cells.append(
                f"{inr(c.per_min('total'))} (GPU {inr(c.per_min('gpu'))}, {c.gpu.utilization:.0%})"
            )
        rows.append(cells)
    return table(["GPU offer", "Low calls/GPU", "Mid", "High"], rows)


def outcome_table(volume: float) -> str:
    rows = []
    for d in I.CALL_DURATIONS:
        c = M.cost("e2e_l4", volume, d, "mid")
        per_call = c.per_min("total") * d
        for name, rate in OUTCOME_RATES:
            rows.append([name, f"{d} min", f"{rate:.0%}", inr(per_call), inr(per_call / rate)])
    return table(
        ["Outcome", "Avg call", "Success rate (est.)", "Cost per call", "Cost per outcome"], rows
    )


def ladder_table() -> str:
    costs = [M.cost(LADDER_GPU, v, d, case).per_min("total") for v, case, d in LADDER_CHECKS]
    rows = [["_Fully loaded cost ₹/min_", "", ""] + [inr(c) for c in costs]]
    for name, price, commit in PRICE_LADDER:
        net = price * (1 - I.PAYMENT_GATEWAY_FEE)
        # Price is per connected minute here. Billing the customer in 30 s pulses
        # only raises revenue, so these margins are the conservative side.
        rows.append(
            [name, inr(price), "₹" + vol(commit) if commit else "none"]
            + [f"{(net - c) / price:.0%}" for c in costs]
        )
    heads = [f"{vol(v)} min, {case} calls/GPU, {d}-min calls" for v, case, d in LADDER_CHECKS]
    return table(["Plan", "Price ₹/min (all-in)", "Min. commitment/month", *heads], rows)


def breakeven_table() -> str:
    rows = []
    for key in SHORTLIST:
        o = M.gpu_offer(key)
        cells = [o.name]
        for target in (2.00, 1.20):
            for case in ("mid", "low"):
                v = M.breakeven_volume(key, 1.5, target, case)
                cells.append(vol(v) if v else "> 50,00,000")
        rows.append(cells)
    return table(
        [
            "GPU offer",
            "≤ ₹2.00/min (mid)",
            "≤ ₹2.00/min (low)",
            "≤ ₹1.20/min (mid)",
            "≤ ₹1.20/min (low)",
        ],
        rows,
    )


def competitor_table() -> str:
    rows = [
        [p, inr(r), note, label, as_of] for p, r, note, label, _src, as_of in I.COMPETITOR_PRICES
    ]
    return table(["Competitor", "₹/min", "Note", "Label", "As of"], rows)


def all_rows():
    for o in I.GPU_OFFERS:
        for d in I.CALL_DURATIONS:
            for v in I.VOLUMES:
                for case in ("low", "mid", "high"):
                    for s in M.strategies_for(o):
                        c = M.cost(o.key, v, d, case, strategy=s)
                        yield {
                            "offer": o.key,
                            "provider": o.provider,
                            "gpu": o.gpu,
                            "india_residency": o.india_residency,
                            "minutes": v,
                            "avg_call_min": d,
                            "calls_per_gpu_case": case,
                            "calls_per_gpu": c.gpu.calls_per_gpu,
                            "strategy": s,
                            "peak_gpus": c.gpu.peak_gpus,
                            "gpu_hours": round(c.gpu.gpu_hours, 1),
                            "gpu_utilization": round(c.gpu.utilization, 3),
                            **{
                                f"{p}_inr_per_min": round(c.per_min(p), 4)
                                for p in (
                                    "gpu",
                                    "cpu",
                                    "storage",
                                    "telephony",
                                    "fixed",
                                    "variable",
                                    "total",
                                )
                            },
                        }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv", help="write every scenario row to this CSV file")
    ap.add_argument(
        "--update-doc", action="store_true", help=f"replace the generated block in {DOC_PATH}"
    )
    args = ap.parse_args(argv)

    if args.update_doc:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            print_tables()
        update_doc(buf.getvalue())
        print(f"Updated {DOC_PATH}", file=sys.stderr)
    else:
        print_tables()

    if args.csv:
        rows = list(all_rows())
        with open(args.csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"Wrote {len(rows)} rows to {args.csv}", file=sys.stderr)
    return 0


DOC_PATH = os.path.join("research", "UNIT_ECONOMICS.md")
BEGIN, END = "<!-- BEGIN GENERATED TABLES -->", "<!-- END GENERATED TABLES -->"


def update_doc(generated: str, path: str = DOC_PATH) -> None:
    with open(path, encoding="utf-8") as f:
        doc = f.read()
    head, rest = doc.split(BEGIN, 1)
    _, tail = rest.split(END, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"{head}{BEGIN}\n\n{generated.strip()}\n\n{END}{tail}")


def print_tables() -> None:
    p = print
    p(
        f"_USD/INR {I.USD_INR}. Prices exclude GST. "
        f"Calls per GPU are **{I.CALLS_PER_GPU_LABEL}**._\n"
    )
    p("#### GPU offers\n")
    p(gpu_offers_table())
    p("\n#### Telephony offers\n")
    p(telephony_table())
    for d in I.CALL_DURATIONS:
        p(f"\n#### Headline: shortlisted stacks, {d}-minute average call, mid calls/GPU\n")
        p(headline_table(d))
    for d in I.CALL_DURATIONS:
        p(f"\n#### All GPU offers, {d}-minute calls, mid calls/GPU: total ₹/min (GPU ₹/min)\n")
        p(all_offers_table(d))
    for key in ("e2e_l4", "e2e_l40s", "e2e_h100"):
        o = M.gpu_offer(key)
        p(
            f"\n#### GPU ₹ per served minute: {o.provider} {o.gpu} "
            f"at {inr(o.price_inr_per_hour)}/h\n"
        )
        p(sensitivity_grid(key))
    for v in (100_000, 1_000_000):
        p(f"\n#### Calls-per-GPU sensitivity at {vol(v)} min/month, 1.5-min calls: total ₹/min\n")
        p(cpg_sensitivity(v, 1.5))
    p("\n#### Platform volume needed to reach a fully loaded cost target (1.5-min calls)\n")
    p(breakeven_table())
    p("\n#### Cost per outcome at 1,00,000 min/month, E2E L4, mid calls/GPU\n")
    p(outcome_table(100_000))
    p("\n#### Draft price ladder and gross margin (E2E L4, Plivo)\n")
    p(ladder_table())
    p("\n#### Competitor list prices\n")
    p(competitor_table())


if __name__ == "__main__":
    raise SystemExit(main())
