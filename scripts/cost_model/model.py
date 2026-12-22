"""MIVA unit-economics model (v1). Standard library only.

Cost per connected minute = (GPU + CPU/orchestration + storage + telephony
+ fixed platform) / connected minutes in the month.

Demand model: within each hour, calls are an M/G/inf system, so the number of
calls in progress is Poisson with mean = average concurrency for that hour
(exact for Poisson arrivals and any call-length distribution). Capacity is
sized to a quantile of that distribution, hour by hour.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from . import inputs as I


# --------------------------------------------------------------------------
# Poisson helpers
# --------------------------------------------------------------------------
def poisson_quantile(lam: float, q: float) -> int:
    """Smallest n with P(N <= n) >= q for N ~ Poisson(lam)."""
    if lam <= 0:
        return 0
    if lam > 400:  # normal approximation, plenty accurate at this size
        z = _norm_ppf(q)
        return max(0, math.ceil(lam + z * math.sqrt(lam) - 0.5))
    p = math.exp(-lam)
    cdf = p
    n = 0
    while cdf < q:
        n += 1
        p *= lam / n
        cdf += p
    return n


def expected_ceil_div(lam: float, k: float) -> float:
    """E[ceil(N / k)] for N ~ Poisson(lam): mean workers needed if capacity
    follows demand second by second (serverless)."""
    if lam <= 0:
        return 0.0
    if lam > 400:
        return lam / k + 0.5  # ceil adds about half a worker on average
    p = math.exp(-lam)
    total = 0.0
    n = 0
    tail = 1.0 - p
    while tail > 1e-12 or n < lam:
        n += 1
        p *= lam / n
        tail -= p
        total += p * math.ceil(n / k)
        if n > lam + 50 * math.sqrt(lam) + 50:
            break
    return total


def _norm_ppf(q: float) -> float:
    # Acklam's rational approximation; |error| < 1.2e-9.
    a = [
        -3.969683028665376e01,
        2.209460984245205e02,
        -2.759285104469687e02,
        1.383577518672690e02,
        -3.066479806614716e01,
        2.506628277459239e00,
    ]
    b = [
        -5.447609879822406e01,
        1.615858368580409e02,
        -1.556989798598866e02,
        6.680131188771972e01,
        -1.328068155288572e01,
    ]
    c = [
        -7.784894002430293e-03,
        -3.223964580411365e-01,
        -2.400758277161838e00,
        -2.549671500461463e00,
        4.374664141464968e00,
        2.938163982698783e00,
    ]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00, 3.754408661907416e00]
    plow = 0.02425
    if q < plow:
        r = math.sqrt(-2 * math.log(q))
        return (((((c[0] * r + c[1]) * r + c[2]) * r + c[3]) * r + c[4]) * r + c[5]) / (
            (((d[0] * r + d[1]) * r + d[2]) * r + d[3]) * r + 1
        )
    if q > 1 - plow:
        return -_norm_ppf(1 - q)
    r = q - 0.5
    s = r * r
    return (
        (((((a[0] * s + a[1]) * s + a[2]) * s + a[3]) * s + a[4]) * s + a[5])
        * r
        / (((((b[0] * s + b[1]) * s + b[2]) * s + b[3]) * s + b[4]) * s + 1)
    )


# --------------------------------------------------------------------------
# Demand
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class HourBucket:
    hours: int  # how many hours of the month look like this one
    concurrency: float  # mean calls in progress (worker occupancy) in that hour


def hourly_buckets(
    minutes_per_month: float,
    avg_call_min: float,
    overhead_min_per_call: float = I.OVERHEAD_MIN_PER_CALL,
) -> list[HourBucket]:
    occupancy = 1.0 + overhead_min_per_call / avg_call_min
    weights = []
    for dt in I.DAY_TYPES.values():
        for s in I.WEEKDAY_HOURLY_SHAPE:
            weights.append((dt["days"], dt["factor"] * s))
    total_w = sum(days * w for days, w in weights)
    out = []
    for days, w in weights:
        minutes_in_hour = minutes_per_month * w / total_w
        out.append(HourBucket(days, minutes_in_hour * occupancy / 60.0))
    return out


def worker_minutes(buckets: list[HourBucket]) -> float:
    return sum(b.hours * b.concurrency * 60 for b in buckets)


# --------------------------------------------------------------------------
# GPU
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class GpuResult:
    offer: I.GpuOffer
    strategy: str  # always_on / autoscale / serverless
    calls_per_gpu: float
    peak_gpus: int
    gpu_hours: float
    cost_inr: float
    utilization: float  # served worker-minutes / provisioned call-slot-minutes


def calls_per_gpu(offer: I.GpuOffer, case: str) -> float:
    return I.CALLS_PER_GPU[I.gpu_family(offer.gpu)][case]


def strategies_for(offer: I.GpuOffer) -> list[str]:
    return {
        "hourly": ["always_on", "autoscale"],
        "monthly": ["always_on"],
        "per_second": ["serverless"],
    }[offer.billing]


def gpu_cost(
    offer: I.GpuOffer,
    buckets: list[HourBucket],
    strategy: str,
    cpg: float,
    quantile: float = I.PROVISION_QUANTILE,
    min_warm: int = I.MIN_WARM_GPUS,
) -> GpuResult:
    min_warm = max(min_warm, offer.min_gpus)
    per_hour = [
        max(min_warm, math.ceil(poisson_quantile(b.concurrency, quantile) / cpg)) for b in buckets
    ]
    peak = max(per_hour)
    if strategy == "always_on":
        gpu_hours = peak * I.HOURS_PER_MONTH
    elif strategy == "autoscale":
        gpu_hours = sum(n * b.hours for n, b in zip(per_hour, buckets, strict=True))
    elif strategy == "serverless":
        gpu_hours = sum(expected_ceil_div(b.concurrency, cpg) * b.hours for b in buckets)
        gpu_hours *= 1 + I.SERVERLESS_IDLE_OVERHEAD
    else:
        raise ValueError(strategy)
    served = worker_minutes(buckets)
    util = served / (gpu_hours * 60 * cpg) if gpu_hours else 0.0
    return GpuResult(
        offer, strategy, cpg, peak, gpu_hours, gpu_hours * offer.price_inr_per_hour, util
    )


def best_gpu(offer: I.GpuOffer, buckets: list[HourBucket], cpg: float) -> GpuResult:
    return min(
        (gpu_cost(offer, buckets, s, cpg) for s in strategies_for(offer)), key=lambda r: r.cost_inr
    )


# --------------------------------------------------------------------------
# CPU, storage, telephony
# --------------------------------------------------------------------------
def cpu_cost(buckets: list[HourBucket]) -> float:
    node_hours = 0.0
    for b in buckets:
        n = max(
            I.MIN_CPU_NODES,
            math.ceil(poisson_quantile(b.concurrency, I.PROVISION_QUANTILE) / I.CALLS_PER_CPU_NODE),
        )
        node_hours += n * b.hours
    return node_hours * I.CPU_NODE_PRICE_INR_HOUR


def storage_cost(minutes_per_month: float) -> float:
    gb = minutes_per_month * I.RECORDING_MB_PER_MIN * I.RECORDING_RETENTION_MONTHS / 1024
    return gb * I.OBJECT_STORAGE_INR_GB_MONTH + minutes_per_month * I.BANDWIDTH_INR_PER_MIN


def telephony_offer(key: str) -> I.TelephonyOffer:
    for t in I.TELEPHONY_OFFERS:
        if t.key == key:
            return t
    raise KeyError(key)


def billed_minutes_per_call(avg_call_min: float, pulse_seconds: int) -> float:
    """Expected billed minutes when each call rounds up to whole pulses.
    For a spread of call lengths the round-up averages half a pulse."""
    return avg_call_min + pulse_seconds / 120.0


def telephony_cost(minutes_per_month: float, avg_call_min: float, key: str) -> float:
    t = telephony_offer(key)
    calls = minutes_per_month / avg_call_min
    usage = calls * billed_minutes_per_call(avg_call_min, t.pulse_seconds) * t.inr_per_min
    numbers = max(I.MIN_NUMBERS, math.ceil(minutes_per_month / I.MINUTES_PER_NUMBER))
    a2p = minutes_per_month * I.OUTBOUND_SHARE * I.A2P_TERMINATION_INR_PER_MIN
    return usage + numbers * t.number_inr_month + a2p


# --------------------------------------------------------------------------
# Totals
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class CostBreakdown:
    minutes: float
    avg_call_min: float
    gpu: GpuResult
    cpu_inr: float
    storage_inr: float
    telephony_inr: float
    fixed_inr: float

    @property
    def variable_inr(self) -> float:
        return self.gpu.cost_inr + self.cpu_inr + self.storage_inr + self.telephony_inr

    @property
    def total_inr(self) -> float:
        return self.variable_inr + self.fixed_inr

    def per_min(self, part: str) -> float:
        val = {
            "gpu": self.gpu.cost_inr,
            "cpu": self.cpu_inr,
            "storage": self.storage_inr,
            "telephony": self.telephony_inr,
            "fixed": self.fixed_inr,
            "cpu_storage_fixed": self.cpu_inr + self.storage_inr + self.fixed_inr,
            "variable": self.variable_inr,
            "total": self.total_inr,
        }[part]
        return val / self.minutes


def cost(
    offer_key: str,
    minutes: float,
    avg_call_min: float,
    case: str = "mid",
    telephony_key: str = I.DEFAULT_TELEPHONY,
    strategy: str | None = None,
    cpg_override: float | None = None,
) -> CostBreakdown:
    offer = gpu_offer(offer_key)
    buckets = hourly_buckets(minutes, avg_call_min)
    cpg = cpg_override if cpg_override is not None else calls_per_gpu(offer, case)
    g = gpu_cost(offer, buckets, strategy, cpg) if strategy else best_gpu(offer, buckets, cpg)
    return CostBreakdown(
        minutes,
        avg_call_min,
        g,
        cpu_cost(buckets),
        storage_cost(minutes),
        telephony_cost(minutes, avg_call_min, telephony_key),
        I.FIXED_PLATFORM_INR_MONTH,
    )


def gpu_offer(key: str) -> I.GpuOffer:
    for o in I.GPU_OFFERS:
        if o.key == key:
            return o
    raise KeyError(key)


def gpu_inr_per_min_simple(price_inr_hour: float, cpg: float, utilization: float) -> float:
    """Closed form used in the sensitivity grid: GPU cost per served minute."""
    return price_inr_hour / 60.0 / (cpg * utilization)


def breakeven_volume(
    offer_key: str,
    avg_call_min: float,
    target_inr_per_min: float,
    case: str = "mid",
    lo: float = 1_000,
    hi: float = 5_000_000,
) -> float | None:
    """Smallest monthly platform volume (to the nearest 1,000 min) at which the
    fully loaded cost per minute is at or below the target. Cost per minute is
    not perfectly monotonic (GPU step changes), so this scans upward."""
    v = lo
    while v <= hi:
        if cost(offer_key, v, avg_call_min, case).per_min("total") <= target_inr_per_min:
            return v
        v = v + 1_000 if v < 100_000 else v + 10_000
    return None
