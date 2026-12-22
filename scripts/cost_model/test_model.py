"""Tests for the cost model. Run from the repo root:

python3 -m unittest scripts.cost_model.test_model -v
"""

import contextlib
import io
import math
import os
import tempfile
import unittest

from . import inputs as I
from . import model as M
from . import report as R


class PoissonTests(unittest.TestCase):
    def test_quantile_known_values(self):
        # P(N<=3 | 1) = 0.981, P(N<=4 | 1) = 0.996
        self.assertEqual(M.poisson_quantile(1.0, 0.99), 4)
        # P(N<=17 | 10) = 0.9857, P(N<=18 | 10) = 0.9928
        self.assertEqual(M.poisson_quantile(10.0, 0.99), 18)
        self.assertEqual(M.poisson_quantile(0.0, 0.99), 0)

    def test_quantile_normal_branch_is_continuous(self):
        exact = M.poisson_quantile(399.0, 0.99)
        approx = M.poisson_quantile(401.0, 0.99)
        self.assertLessEqual(abs(exact - approx), 4)

    def test_expected_ceil_div(self):
        # k=1 -> E[N] = lambda
        self.assertAlmostEqual(M.expected_ceil_div(3.0, 1), 3.0, places=6)
        # very large k -> P(N >= 1) = 1 - e^-lambda
        self.assertAlmostEqual(M.expected_ceil_div(0.5, 1000), 1 - math.exp(-0.5), places=6)
        self.assertEqual(M.expected_ceil_div(0.0, 8), 0.0)


class DemandTests(unittest.TestCase):
    def test_buckets_cover_month_and_conserve_minutes(self):
        b = M.hourly_buckets(100_000, 2.0, overhead_min_per_call=0.1)
        self.assertEqual(sum(x.hours for x in b), I.HOURS_PER_MONTH)
        self.assertAlmostEqual(M.worker_minutes(b), 100_000 * 1.05, places=3)

    def test_shorter_calls_need_more_worker_time(self):
        short = M.worker_minutes(M.hourly_buckets(10_000, 1.5))
        long = M.worker_minutes(M.hourly_buckets(10_000, 4.0))
        self.assertGreater(short, long)


class GpuTests(unittest.TestCase):
    def test_always_on_never_cheaper_than_autoscale(self):
        offer = M.gpu_offer("e2e_l4")
        for v in I.VOLUMES:
            b = M.hourly_buckets(v, 1.5)
            on = M.gpu_cost(offer, b, "always_on", 8)
            auto = M.gpu_cost(offer, b, "autoscale", 8)
            self.assertGreaterEqual(on.cost_inr, auto.cost_inr)

    def test_one_warm_gpu_floor(self):
        r = M.gpu_cost(M.gpu_offer("e2e_l4"), M.hourly_buckets(1_000, 1.5), "always_on", 8)
        self.assertEqual(r.gpu_hours, I.HOURS_PER_MONTH)
        self.assertAlmostEqual(r.cost_inr, 49.0 * 720)

    def test_min_gpus_respected(self):
        r = M.gpu_cost(
            M.gpu_offer("yotta_l40s_cluster"), M.hourly_buckets(1_000, 1.5), "always_on", 18
        )
        self.assertEqual(r.peak_gpus, 4)

    def test_utilization_bounded(self):
        for key in ("e2e_l4", "runpod_l4_serverless", "e2e_h100_commit"):
            for v in I.VOLUMES:
                c = M.cost(key, v, 1.5)
                self.assertGreater(c.gpu.utilization, 0)
                self.assertLessEqual(c.gpu.utilization, 1.0)

    def test_simple_formula(self):
        self.assertAlmostEqual(M.gpu_inr_per_min_simple(60, 10, 0.5), 0.2)


class TotalsTests(unittest.TestCase):
    def test_scale_lowers_cost_per_minute(self):
        costs = [M.cost("e2e_l4", v, 1.5).per_min("total") for v in I.VOLUMES]
        self.assertEqual(costs, sorted(costs, reverse=True))

    def test_parts_add_up(self):
        c = M.cost("e2e_l40s", 100_000, 4.0)
        parts = sum(c.per_min(p) for p in ("gpu", "cpu", "storage", "telephony", "fixed"))
        self.assertAlmostEqual(parts, c.per_min("total"))

    def test_telephony_pulse_rounding(self):
        self.assertAlmostEqual(M.billed_minutes_per_call(1.5, 30), 1.75)
        self.assertAlmostEqual(M.billed_minutes_per_call(4.0, 60), 4.5)
        # Plivo, 10k min of 2-min calls: 5,000 calls x 2.25 billed min x 0.38 + 2 numbers x 200
        a2p = 10_000 * I.OUTBOUND_SHARE * I.A2P_TERMINATION_INR_PER_MIN
        self.assertAlmostEqual(
            M.telephony_cost(10_000, 2.0, "plivo"), 5_000 * 2.25 * 0.38 + 2 * 200 + a2p
        )

    def test_breakeven_is_consistent(self):
        v = M.breakeven_volume("e2e_l4", 1.5, 2.0)
        self.assertIsNotNone(v)
        self.assertLessEqual(M.cost("e2e_l4", v, 1.5).per_min("total"), 2.0)
        self.assertGreater(M.cost("e2e_l4", v - 1_000, 1.5).per_min("total"), 2.0)


class InputHygieneTests(unittest.TestCase):
    def test_every_number_is_labelled_and_sourced(self):
        for o in I.GPU_OFFERS:
            self.assertIn(o.label, {"quoted", "estimated", "measured"}, o.key)
            self.assertTrue(o.source and o.as_of, o.key)
            self.assertGreater(o.price_inr_per_hour, 0, o.key)
            I.gpu_family(o.gpu)  # every offer maps to a calls-per-GPU estimate
        for t in I.TELEPHONY_OFFERS:
            self.assertIn(t.label, {"quoted", "estimated", "measured"}, t.key)
            self.assertTrue(t.source and t.as_of, t.key)

    def test_keys_unique(self):
        keys = [o.key for o in I.GPU_OFFERS]
        self.assertEqual(len(keys), len(set(keys)))

    def test_calls_per_gpu_ordered(self):
        for fam, r in I.CALLS_PER_GPU.items():
            self.assertLess(r["low"], r["mid"], fam)
            self.assertLess(r["mid"], r["high"], fam)


class ReportTests(unittest.TestCase):
    def test_report_runs_and_writes_csv(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "rows.csv")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(R.main(["--csv", path]), 0)
            self.assertIn("Draft price ladder", out.getvalue())
            with open(path) as f:
                lines = f.readlines()
            self.assertGreater(len(lines), 100)


if __name__ == "__main__":
    unittest.main()
