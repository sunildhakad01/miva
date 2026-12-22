"""Inputs for the MIVA cost model (v1).

Every number carries a label:

* ``quoted``    - read from a provider's published price page on the date given.
* ``estimated`` - an engineering estimate. Not measured. Replace with a measurement.
* ``measured``  - measured by MIVA on its own hardware. (None yet in v1.)

Prices exclude GST. MIVA is GST-registered, so GST on Indian providers is
recoverable as input tax credit, and imported services fall under reverse
charge, which is also creditable. GST is therefore left out of cost of goods.

When you change a number, change its source and date too.
"""

from dataclasses import dataclass, field

# --------------------------------------------------------------------------
# Currency
# --------------------------------------------------------------------------
USD_INR = 92.76  # quoted: Bank of England USD/INR 92.7584 for 2026-12-10
USD_INR_SOURCE = (
    "https://www.poundsterlinglive.com/data/currencies/usd-pairs/"
    "USDINR-exchange-rate/history/2026 (read 2026-12-14)"
)

HOURS_PER_MONTH = 720  # 30-day month, used for hourly-billed capacity


@dataclass(frozen=True)
class GpuOffer:
    """One way to rent one GPU."""

    key: str
    provider: str
    gpu: str
    price_inr_per_hour: float
    billing: str  # "hourly", "monthly" (reserved, always on) or "per_second" (serverless)
    india_residency: bool
    label: str  # quoted / estimated / measured
    source: str
    as_of: str
    notes: str = ""
    variant: str = ""  # short tag shown in tables, e.g. "on-demand", "reserved"
    min_gpus: int = 1  # smallest unit the provider rents

    @property
    def name(self) -> str:
        return f"{self.provider} {self.gpu}" + (f" ({self.variant})" if self.variant else "")


def _usd(x: float) -> float:
    return round(x * USD_INR, 2)


# Reserved monthly prices are stored as their hourly equivalent over 720 h, and
# are only valid with the always-on strategy.
GPU_OFFERS: list[GpuOffer] = [
    # ---- E2E Networks (India, MeitY-empanelled Indian cloud) ----
    GpuOffer(
        "e2e_l4",
        "E2E Networks",
        "L4 24GB",
        49.0,
        "hourly",
        True,
        "quoted",
        "https://www.e2enetworks.com/pricing",
        "2026-12-10",
        "On-demand, excl. 18% GST. No committed rate published for L4.",
    ),
    GpuOffer(
        "e2e_l40s",
        "E2E Networks",
        "L40S 48GB",
        102.0,
        "hourly",
        True,
        "quoted",
        "https://www.e2enetworks.com/pricing",
        "2026-12-10",
        "On-demand, excl. GST.",
    ),
    GpuOffer(
        "e2e_a100_80",
        "E2E Networks",
        "A100 80GB",
        189.0,
        "hourly",
        True,
        "quoted",
        "https://www.e2enetworks.com/pricing",
        "2026-12-10",
        "On-demand, excl. GST.",
    ),
    GpuOffer(
        "e2e_h100",
        "E2E Networks",
        "H100 80GB",
        379.05,
        "hourly",
        True,
        "quoted",
        "https://www.e2enetworks.com/pricing",
        "2026-12-10",
        "On-demand, excl. GST.",
        variant="on-demand",
    ),
    GpuOffer(
        "e2e_h100_commit",
        "E2E Networks",
        "H100 80GB",
        347.70,
        "monthly",
        True,
        "quoted",
        "https://www.e2enetworks.com/pricing",
        "2026-12-10",
        "Committed hourly rate; contract term not stated on page.",
        variant="committed",
    ),
    GpuOffer(
        "e2e_a100_80_spot",
        "E2E Networks",
        "A100 80GB",
        66.0,
        "hourly",
        True,
        "quoted",
        "https://www.e2enetworks.com/pricing",
        "2026-12-14",
        "Spot: interruptible, offered on a subset of the fleet. Needs an on-demand floor.",
        variant="spot",
    ),
    GpuOffer(
        "e2e_h100_spot",
        "E2E Networks",
        "H100 80GB",
        70.0,
        "hourly",
        True,
        "quoted",
        "https://www.e2enetworks.com/pricing",
        "2026-12-14",
        "Spot: interruptible, offered on a subset of the fleet. Needs an on-demand floor.",
        variant="spot",
    ),
    GpuOffer(
        "e2e_t4",
        "E2E Networks",
        "T4 16GB",
        30.0,
        "hourly",
        True,
        "quoted",
        "https://www.e2enetworks.com/pricing",
        "2026-12-10",
        "On-demand, excl. GST.",
    ),
    # ---- Yotta Shakti Cloud (India) ----
    GpuOffer(
        "yotta_l40s",
        "Yotta Shakti Cloud",
        "L40S 48GB",
        302.0,
        "hourly",
        True,
        "quoted",
        "https://shakticloud.ai/pricing.html",
        "2026-12-14",
        "VM on-demand.",
        variant="on-demand VM",
    ),
    GpuOffer(
        "yotta_l40s_reserved",
        "Yotta Shakti Cloud",
        "L40S 48GB",
        round(178120 / HOURS_PER_MONTH, 2),
        "monthly",
        True,
        "quoted",
        "https://shakticloud.ai/pricing.html",
        "2026-12-14",
        "VM dedicated, Rs 1,78,120 per month.",
        variant="reserved VM",
    ),
    GpuOffer(
        "yotta_l40s_cluster",
        "Yotta Shakti Cloud",
        "L40S 48GB",
        217.0,
        "monthly",
        True,
        "quoted",
        "https://shakticloud.ai/pricing.html",
        "2026-12-14",
        "4x L40S cluster, per GPU-hour; term not stated, treated as always-on "
        "with a 4-GPU minimum.",
        variant="4-GPU cluster",
        min_gpus=4,
    ),
    GpuOffer(
        "yotta_h100_reserved",
        "Yotta Shakti Cloud",
        "H100 80GB",
        round(392740 / HOURS_PER_MONTH, 2),
        "monthly",
        True,
        "quoted",
        "https://shakticloud.ai/pricing.html",
        "2026-12-14",
        "VM dedicated, Rs 3,92,740 per month.",
        variant="reserved VM",
    ),
    # ---- Hyperscalers, India regions ----
    GpuOffer(
        "gcp_l4_mumbai",
        "GCP asia-south1",
        "L4 24GB (g2-standard-4)",
        _usd(0.7357),
        "hourly",
        True,
        "quoted",
        "https://calculator.holori.com/gcp/vm/g2-standard-4/asia-south1",
        "2026-01-15",
        "Third-party mirror of GCP list price; confirm on cloud.google.com before use.",
        variant="on-demand",
    ),
    GpuOffer(
        "gcp_l4_mumbai_spot",
        "GCP asia-south1",
        "L4 24GB (g2-standard-4)",
        _usd(0.6441),
        "hourly",
        True,
        "quoted",
        "https://calculator.holori.com/gcp/vm/g2-standard-4/asia-south1",
        "2026-01-15",
        "Spot: can be pre-empted mid-call. Needs live-call migration or a non-spot floor.",
        variant="spot",
    ),
    GpuOffer(
        "aws_l4_mumbai",
        "AWS ap-south-1",
        "L4 24GB (g6.xlarge)",
        _usd(0.9664),
        "hourly",
        True,
        "quoted",
        "https://www.doit.com/compute/spot/ap-south-1/g6.xlarge",
        "2026-12-14",
        "Third-party mirror of AWS list price.",
        variant="on-demand",
    ),
    GpuOffer(
        "aws_l4_mumbai_spot",
        "AWS ap-south-1",
        "L4 24GB (g6.xlarge)",
        _usd(0.45),
        "hourly",
        True,
        "quoted",
        "https://www.doit.com/compute/spot/ap-south-1/g6.xlarge",
        "2026-12-14",
        "Spot was $0.397-$0.505 by zone on the day read; $0.45 used. Pre-emptible.",
        variant="spot",
    ),
    # Azure India GPU prices could not be read from a public page this round.
    GpuOffer(
        "azure_t4_useast",
        "Azure East US (no India price found)",
        "T4 16GB (NC4as_T4_v3)",
        _usd(0.526),
        "hourly",
        False,
        "quoted",
        "https://instances.vantage.sh/azure/vm/nc4ast4-v3",
        "2026-12-13",
        "Reference only. Central India price not published on the page read.",
    ),
    # ---- GPU marketplaces (no India data residency) ----
    GpuOffer(
        "runpod_l4",
        "RunPod Secure Cloud",
        "L4 24GB",
        _usd(0.69),
        "hourly",
        False,
        "quoted",
        "https://www.runpod.io/gpu-pricing",
        "2026-12-14",
        "Pod, on-demand.",
    ),
    GpuOffer(
        "runpod_4090",
        "RunPod Secure Cloud",
        "RTX 4090 24GB",
        _usd(0.89),
        "hourly",
        False,
        "quoted",
        "https://www.runpod.io/gpu-pricing",
        "2026-12-14",
        "Pod. Check NVIDIA GeForce driver terms for datacentre use before relying on it.",
    ),
    GpuOffer(
        "runpod_l40s",
        "RunPod Secure Cloud",
        "L40S 48GB",
        _usd(1.09),
        "hourly",
        False,
        "quoted",
        "https://www.runpod.io/gpu-pricing",
        "2026-12-14",
        "Pod, on-demand.",
    ),
    GpuOffer(
        "runpod_h100",
        "RunPod Secure Cloud",
        "H100 80GB PCIe",
        _usd(2.89),
        "hourly",
        False,
        "quoted",
        "https://www.runpod.io/gpu-pricing",
        "2026-12-14",
        "Pod, on-demand.",
    ),
    GpuOffer(
        "runpod_l4_serverless",
        "RunPod Serverless",
        "L4 24GB",
        _usd(0.75),
        "per_second",
        False,
        "quoted",
        "https://www.runpod.io/gpu-pricing",
        "2026-12-14",
        "Billed per second while a worker runs; scales to zero. Cold starts not modelled.",
        variant="serverless",
    ),
    GpuOffer(
        "runpod_l40s_serverless",
        "RunPod Serverless",
        "L40S 48GB",
        _usd(1.89),
        "per_second",
        False,
        "quoted",
        "https://www.runpod.io/gpu-pricing",
        "2026-12-14",
        "As above.",
        variant="serverless",
    ),
    GpuOffer(
        "vast_l4_median",
        "Vast.ai",
        "L4 24GB",
        _usd(0.33),
        "hourly",
        False,
        "quoted",
        "https://markaicode.com/pricing/vast-ai-pricing/",
        "2026-11-16",
        "Marketplace median; host reliability varies. Not for patient data.",
        variant="median",
    ),
    GpuOffer(
        "vast_4090_median",
        "Vast.ai",
        "RTX 4090 24GB",
        _usd(0.50),
        "hourly",
        False,
        "quoted",
        "https://markaicode.com/pricing/vast-ai-pricing/",
        "2026-11-16",
        "As above.",
        variant="median",
    ),
    GpuOffer(
        "vast_h100_median",
        "Vast.ai",
        "H100 80GB SXM",
        _usd(1.93),
        "hourly",
        False,
        "quoted",
        "https://markaicode.com/pricing/vast-ai-pricing/",
        "2026-11-16",
        "As above.",
        variant="median",
    ),
]


# --------------------------------------------------------------------------
# Concurrent calls per GPU (ESTIMATES, not measured)
# --------------------------------------------------------------------------
# Full pipeline co-located on one GPU: streaming STT + small LLM (3-8B, 4/8-bit)
# + streaming TTS, at a P95 turn latency target around 1 s. Reasoning behind the
# mid case: in a phone call the caller talks ~40-50% of the time, so STT is busy
# most of the call, while the LLM decodes only ~1-3 s per turn and TTS is busy
# only while the agent speaks (~35-50% of the call). Batching across calls makes
# the LLM the usual limit. These ranges MUST be replaced by load-test results
# (see research/UNIT_ECONOMICS.md, "What to measure").
CALLS_PER_GPU: dict[str, dict[str, float]] = {
    # gpu family: low / mid / high
    "T4": {"low": 2, "mid": 4, "high": 6},
    "L4": {"low": 4, "mid": 8, "high": 14},
    "RTX 4090": {"low": 5, "mid": 10, "high": 16},
    "L40S": {"low": 10, "mid": 18, "high": 30},
    "A100": {"low": 14, "mid": 25, "high": 40},
    "H100": {"low": 25, "mid": 45, "high": 70},
}
CALLS_PER_GPU_LABEL = "estimated"


def gpu_family(gpu_name: str) -> str:
    for fam in ("RTX 4090", "L40S", "L4", "T4", "A100", "H100"):
        if fam in gpu_name:
            return fam
    raise KeyError(gpu_name)


# --------------------------------------------------------------------------
# Traffic shape (ESTIMATED: Indian business-hours calling, clinics open Mon-Sat)
# --------------------------------------------------------------------------
# Relative call volume by hour of day (IST) on a weekday.
WEEKDAY_HOURLY_SHAPE = [
    0.02,
    0.01,
    0.01,
    0.01,
    0.01,
    0.02,  # 00-05
    0.05,
    0.20,
    0.50,
    0.90,
    1.00,
    1.00,  # 06-11
    0.90,
    0.70,
    0.85,
    0.90,
    0.90,
    0.80,  # 12-17
    0.60,
    0.40,
    0.25,
    0.10,
    0.05,
    0.03,  # 18-23
]
# Days per 30-day month of each type, and their volume relative to a weekday.
DAY_TYPES = {
    "weekday": {"days": 22, "factor": 1.0},
    "saturday": {"days": 4, "factor": 0.7},
    "sunday": {"days": 4, "factor": 0.25},
}
TRAFFIC_LABEL = "estimated"

# Provisioning: cover the 99th-percentile concurrency in each hour.
PROVISION_QUANTILE = 0.99  # estimated policy choice
MIN_WARM_GPUS = 1  # keep one GPU warm in hourly autoscale (no cold starts)
SERVERLESS_IDLE_OVERHEAD = 0.15  # estimated: extra billed time for idle timeouts / warm-up

# Worker time per call that is not billed talk time: ring time on outbound,
# setup, greeting buffer, teardown. Estimated.
OVERHEAD_MIN_PER_CALL = 0.10


# --------------------------------------------------------------------------
# CPU, orchestration, storage (ESTIMATED except unit prices)
# --------------------------------------------------------------------------
CPU_NODE_PRICE_INR_HOUR = 9.2  # quoted: E2E C3.16GB (8 vCPU/16 GB), 2026-12-10
CPU_NODE_SOURCE = "https://www.e2enetworks.com/pricing (2026-12-10)"
CALLS_PER_CPU_NODE = 50  # estimated: SIP/RTP media, VAD, orchestration per 8 vCPU node
MIN_CPU_NODES = 2  # estimated: HA pair for media/orchestration

# Fixed platform cost per month: API servers, Postgres, Redis, queue,
# monitoring/logging, backups. Estimated from E2E VM prices.
FIXED_PLATFORM_INR_MONTH = 27_000

# Recording storage. 16 kbps Opus mono = 0.12 MB per minute.
RECORDING_MB_PER_MIN = 0.12  # estimated codec choice
RECORDING_RETENTION_MONTHS = 3  # estimated default policy
OBJECT_STORAGE_INR_GB_MONTH = 2.5  # quoted: E2E EOS beyond 250 GB, 2026-12-10
BANDWIDTH_INR_PER_MIN = (
    0.0  # estimated: media stays inside the India DC; E2E publishes no egress fee
)


# --------------------------------------------------------------------------
# Telephony
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class TelephonyOffer:
    key: str
    provider: str
    inr_per_min: float
    pulse_seconds: int
    number_inr_month: float
    label: str
    source: str
    as_of: str
    notes: str = ""


TELEPHONY_OFFERS: list[TelephonyOffer] = [
    TelephonyOffer(
        "plivo",
        "Plivo Zentrunk (India)",
        0.38,
        30,
        200.0,
        "quoted",
        "https://www.plivo.com/sip-trunking/pricing/in/",
        "2026-12-14",
        "Same rate inbound and outbound.",
    ),
    TelephonyOffer(
        "vobiz_via_sarvam",
        "Vobiz (resold by Sarvam)",
        0.40,
        30,
        59.0,
        "quoted",
        "https://docs.sarvam.ai/voice-agents/pricing",
        "2026-12-14",
        "Rs 0.20 per 30 s pulse is Sarvam's resale price, so Vobiz direct is "
        "likely lower. Number Rs 59 per 30 days.",
    ),
    TelephonyOffer(
        "edesy",
        "Edesy SIP trunk",
        0.50,
        60,
        200.0,
        "quoted",
        "https://edesy.in/blog/sip-trunk-providers-india-ai-calling-2026",
        "2026-12",
        "Vendor blog. Pulse and number rental not stated; 60 s and Rs 200 assumed.",
    ),
    TelephonyOffer(
        "exotel_outbound",
        "Exotel (outbound, national)",
        1.15,
        60,
        750.0,
        "quoted",
        "https://www.cloudtalk.io/blog/exotel-pricing/",
        "2026-06",
        "Old third-party rate card; Exotel does not publish current rates. "
        "Number rental Rs 500-1,000 indicative.",
    ),
    TelephonyOffer(
        "twilio",
        "Twilio Elastic SIP (India termination)",
        _usd(0.0659),
        60,
        0.0,
        "quoted",
        "https://www.twilio.com/en-us/sip-trunking/pricing/in",
        "2026-10",
        "Reference only: no voice-enabled India numbers, and domestic VoIP-PSTN "
        "interconnect rules apply. Per-minute billing assumed.",
    ),
]
DEFAULT_TELEPHONY = "plivo"

# TRAI TCCCPR Fourth Amendment (4 Nov 2026, per a secondary source, not yet read
# in the gazette): up to Rs 0.05/min termination charge on A2P calls, excluding
# 140/1600/1601 series, from a date TRAI will notify. Included conservatively.
A2P_TERMINATION_INR_PER_MIN = 0.05  # quoted (secondary source), not yet in force
OUTBOUND_SHARE = 0.5  # estimated share of minutes that are outbound A2P calls it would apply to
MINUTES_PER_NUMBER = 5_000  # estimated: one DID per ~5k min/month (tenants, campaigns)
MIN_NUMBERS = 1


# --------------------------------------------------------------------------
# Commercial inputs
# --------------------------------------------------------------------------
PAYMENT_GATEWAY_FEE = 0.02  # estimated: typical Indian gateway MDR on wallet top-ups
COMPETITOR_PRICES = [
    # provider, INR per agent minute, telephony note, label, source, as_of
    (
        "Sarvam Voice Agents (PAYG)",
        3.50,
        "+Rs 0.40/min if using Sarvam telephony",
        "quoted",
        "https://docs.sarvam.ai/voice-agents/pricing",
        "2026-12-14",
    ),
    (
        "Sarvam Voice Agents (Business)",
        3.00,
        "Rs 1,99,999/month minimum",
        "quoted",
        "https://docs.sarvam.ai/voice-agents/pricing",
        "2026-12-14",
    ),
    (
        "Bolna AI (value)",
        3.68,
        "standard tier Rs 5.52; enterprise 'as low as Rs 1.5/min'",
        "quoted (via MIVA research thread, PR #3)",
        "research/COMPETITOR_ANALYSIS.md",
        "2026-12-14",
    ),
    (
        "Ringg AI",
        6.00,
        "billed per second, telephony included",
        "quoted (via MIVA research thread, PR #3)",
        "research/COMPETITOR_ANALYSIS.md",
        "2026-12-14",
    ),
]


@dataclass
class Scenario:
    minutes_per_month: float
    avg_call_min: float
    calls_per_gpu_case: str = "mid"
    telephony_key: str = DEFAULT_TELEPHONY
    overhead_min_per_call: float = OVERHEAD_MIN_PER_CALL
    extra: dict = field(default_factory=dict)


VOLUMES = [1_000, 10_000, 100_000, 1_000_000]
CALL_DURATIONS = [1.5, 4.0]
