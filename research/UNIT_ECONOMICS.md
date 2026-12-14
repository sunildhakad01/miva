# MIVA unit economics: cost model v1

_Status: v1, 2026-12-14. Prices are **quoted** from public pages on the dates shown. Calls per GPU, traffic shape and overheads are **estimated**. Nothing in this document is **measured** yet._

The model lives in [`scripts/cost_model/`](../scripts/cost_model/). It uses the Python standard library only. The tables at the end of this file are produced by it:

```bash
python3 -m scripts.cost_model.report --update-doc      # refresh the tables below
python3 -m scripts.cost_model.report --csv rows.csv    # every scenario row (offer x volume x call length x calls/GPU x strategy)
python3 -m unittest scripts.cost_model.test_model -v   # tests
```

Change an input in [`inputs.py`](../scripts/cost_model/inputs.py), keep its label, source and date current, and rerun `--update-doc`.

## Labels

| Label | Meaning |
|---|---|
| **quoted** | Read from a provider's published price page on the date given. Third-party mirrors are marked as such. |
| **estimated** | An engineering estimate. Replace with a measurement before making a pricing commitment. |
| **measured** | Measured by MIVA on its own hardware. None yet. |

All prices exclude GST. MIVA can claim input tax credit on Indian providers' GST, and imported services fall under reverse charge, which is also creditable, so GST is left out of cost of goods. USD prices are converted at ₹92.76 (quoted: Bank of England rate for 2026-12-10).

## Findings so far

1. **Telephony, not GPU, is the largest cost at scale.** With Plivo's quoted ₹0.38/min and 30-second pulses, telephony costs ₹0.44/min on 1.5-minute calls and ₹0.40/min on 4-minute calls. Number rental and a possible TRAI A2P termination charge come on top. At 10 lakh min/month on an E2E L4 stack, telephony is about 70% of the ₹0.71/min fully loaded cost. Carrier negotiation is worth as much as model optimisation.
2. **The ₹1.20/min COGS target is reachable, but only with pooled volume.** The platform has a floor of about ₹76,000 per month: one warm GPU (₹35,280 on E2E L4), two CPU nodes for media and orchestration (₹13,248), and fixed services (₹27,000, estimated). On E2E L4 with mid estimates, fully loaded cost per minute falls to ₹2.00 at about 51,000 platform minutes per month and to ₹1.20 at about 1.4 lakh. With the low calls-per-GPU estimate, those points move to about 67,000 and 2.2 lakh.
3. **Below about 50,000 min/month, every plan loses money.** At 10,000 min/month, cost is about ₹8/min, almost all of it idle capacity. Early tenants should share one pool, and the pilot phase needs a budget for that.
4. **Small GPUs win at MIVA's likely volumes.** Up to a few lakh minutes per month, one H100 sits mostly idle (5% utilisation at 1 lakh min). L4-class cards scale in smaller steps and track the daily curve better. Bigger GPUs only catch up at around 10 lakh min/month, and only if their calls-per-GPU estimates hold.
5. **E2E Networks is the cheapest India-resident option found.** E2E L4 at ₹49/h on demand is cheaper than GCP Mumbai (₹68/h) and AWS Mumbai (₹90/h) on demand. Yotta's published prices are 2-3 times E2E's for the same GPU. Spot capacity is the wild card: E2E lists H100 spot at ₹70/h and A100 80GB spot at ₹66/h, and AWS Mumbai L4 spot is about ₹42/h. With the mid estimate, an H100 at ₹70/h gives the cheapest India-resident GPU minute at 10 lakh min/month (₹0.07, against ₹0.16 for an L4 on demand). Spot can be interrupted mid-call, though, so it is only usable above an on-demand floor, with calls able to move between workers.
6. **Daily utilisation is the second-biggest lever after calls per GPU.** Indian call traffic is concentrated in business hours. In the estimated traffic shape the busiest hour carries 2.7 times the average load. Hourly autoscaling lifts GPU utilisation from 3% to 66% as volume grows from 10,000 to 10 lakh min/month. Outbound campaigns can be scheduled into troughs, which raises utilisation further. The dialer should do this.
7. **Serverless (per-second) GPUs lower the cost of starting out**, but none were found with India data residency. RunPod Serverless L4 brings GPU cost at 1,000 min/month down to ₹1.39/min, against ₹35/min for an always-on GPU. It is a fit for non-health tenants who don't need Indian data residency, and for burst overflow. Cold starts are not modelled and must be measured.
8. **The draft price ladder keeps a positive gross margin at ≥ 1 lakh platform minutes**, even with the low calls-per-GPU estimate (14% to 45%, see the ladder table). At 10 lakh minutes, margins are 52% to 74%.
9. **Large enterprise deals will be priced against about ₹1.5/min.** Bolna advertises enterprise pricing "as low as ₹1.5/min" (from the research thread, PR #3). At 10 lakh platform minutes, cost is ₹0.71-0.87/min, which leaves room. At 1 lakh it is ₹1.39-1.60, which does not. Below about 5 lakh platform minutes, do not match ₹1.5.

## How the model works

**Demand.** A month is 30 days: 22 weekdays, 4 Saturdays at 70% of weekday volume and 4 Sundays at 25%. Each weekday hour has a relative weight (estimated; peak 10:00-12:00 IST, near zero overnight). Monthly minutes are spread over these 720 hours. Each call also holds a worker for 0.1 min that is not billed (ring time, setup, teardown; estimated), so short calls use relatively more capacity.

**Concurrency.** Within an hour, the number of calls in progress follows a Poisson distribution with mean equal to the average concurrency (exact for an M/G/∞ queue: random arrivals, any call-length distribution). Capacity is sized to the 99th percentile of that distribution, hour by hour.

**GPU strategies.**

| Strategy | Applies to | GPU-hours billed |
|---|---|---|
| `always_on` | hourly and reserved offers | peak GPUs × 720 h |
| `autoscale` | hourly offers | sum over hours of GPUs needed that hour, never below 1 warm GPU |
| `serverless` | per-second offers | expected GPUs in use (E[⌈N / calls-per-GPU⌉]) × hours, plus 15% for idle timeouts |

The cheapest valid strategy is reported for each offer. **GPU utilisation** is served worker-minutes divided by provisioned call-slot-minutes.

**Calls per GPU (estimated).** The full pipeline (streaming STT, a 3-8B LLM quantised to 4 or 8 bits, streaming TTS) runs on one GPU at a P95 turn latency of about one second. In a phone call the caller talks 40-50% of the time, the LLM decodes for only 1-3 seconds per turn, and TTS works only while the agent speaks. Batching across calls usually makes the LLM the bottleneck.

| GPU | Low | Mid | High |
|---|---|---|---|
| T4 16GB | 2 | 4 | 6 |
| L4 24GB | 4 | 8 | 14 |
| RTX 4090 24GB | 5 | 10 | 16 |
| L40S 48GB | 10 | 18 | 30 |
| A100 80GB | 14 | 25 | 40 |
| H100 80GB | 25 | 45 | 70 |

These are the numbers most likely to be wrong. The sensitivity grids below show cost per minute for any measured value.

**CPU and platform (estimated).** Media and orchestration nodes are E2E C3.16GB (8 vCPU, ₹9.2/h quoted), 50 concurrent calls per node, at least two nodes for HA, autoscaled hourly. Fixed services (API, Postgres, Redis, queue, monitoring, backups) are set at ₹27,000/month. Recordings are 16 kbps Opus (0.12 MB/min) kept for 3 months at ₹2.5/GB-month (quoted E2E object storage). Media stays inside the India data centre, so bandwidth is set to zero; E2E publishes no egress fee.

**Telephony.** Each call is billed in whole pulses, which averages half a pulse of round-up per call. Plivo Zentrunk is the default (₹0.38/min, 30 s pulse, ₹200/number/month, quoted). One number is assumed per 5,000 min/month (estimated). The model also adds the TRAI TCCCPR Fourth Amendment (4 Nov 2026) termination charge of up to ₹0.05/min on A2P calls, excluding the 140/1600/1601 series. It is not in force until TRAI notifies a date, and is so far known only from a secondary source. Applied to an estimated 50% outbound share, it adds ₹0.025/min.

**Not modelled in v1:** cold-start latency, spot pre-emption, live-call migration, mixing reserved and on-demand capacity, separate GPU pools for STT, LLM and TTS, hosted-API stacks (paying per token or per character instead of renting GPUs), support and sales costs, and payment-gateway fees beyond the 2% in the ladder.

## India data residency

All E2E, Yotta, GCP `asia-south1` and AWS `ap-south-1` rows keep data in India. RunPod, Vast.ai and the Azure reference row do not. Healthcare tenants, starting with MediVault, should be restricted to India-resident offers; at 1 lakh min/month, E2E L4 costs about ₹0.18/min more than the cheapest non-India option (Vast.ai L4). Azure Central India GPU prices could not be read from a public page this round and are still to be checked.

## Draft price ladder

All-in prices include telephony and are billed per connected minute in 30-second pulses. Pulse billing raises revenue, so the margins in the ladder table understate it.

| Plan | ₹/min | Minimum per month | Positioning |
|---|---|---|---|
| Starter (pay as you go) | 3.00 | none | Below Sarvam's ₹3.50 + ₹0.40 telephony, with 30 s instead of 60 s rounding |
| Growth | 2.60 | ₹25,000 | Small clinics and SMBs |
| Scale | 2.25 | ₹1,50,000 | Hospital chains, collections, D2C |
| Enterprise | 1.90 | ₹4,00,000 (about 2.1 lakh min) | Only once platform volume is above about 2 lakh min/month |

Guard rails:

- Do not sell Enterprise below ₹1.90 until calls per GPU is measured. At ₹1.90 with the low estimate and 1 lakh platform minutes, margin is only 15%.
- Concurrency caps per plan protect the peak hour, because the peak drives GPU count.
- Offer an off-peak outbound rate (for example ₹0.30/min lower outside 10:00-17:00) once the dialer can shift campaigns, since off-peak minutes cost almost nothing extra.
- Pass telephony through at cost for tenants who bring their own SIP trunk, and price the agent minute alone (about ₹0.50/min less).

## What to measure next

1. **Calls per GPU at P95 latency** for each candidate stack (from the model and license research) on E2E L4 and L40S. Load test with recorded Hindi, English and Hinglish caller audio, ramping concurrent calls until P95 time-to-first-audio passes the target. This needs paid GPU hours (about ₹49-102/h on E2E) and will be requested before spending.
2. **Duty cycles** of STT, LLM and TTS per call on real conversations, to decide whether to split them into separate pools.
3. **Telephony quotes** from Plivo, Vobiz, Exotel, Tata Tele and Airtel for 1 lakh and 10 lakh min/month, including channel or concurrency fees, DND scrubbing and the 140/1600-series numbering rules for outbound.
4. **Cold start** for serverless and scale-up from zero, to set the warm-pool size.
5. **Real traffic shape** from MediVault's call logs (counts by hour, no content), to replace the estimated hourly weights.
6. **Fixed platform cost** once the deployment architecture is settled.

## Generated tables

Columns marked ₹/min are per connected minute. "Total" includes the fixed platform cost spread over the platform's monthly minutes.

<!-- BEGIN GENERATED TABLES -->

_USD/INR 92.76. Prices exclude GST. Calls per GPU are **estimated**._

#### GPU offers

| Provider | GPU | ₹/GPU-hour | Billing | India residency | Label | As of | Source |
|---|---|---|---|---|---|---|---|
| E2E Networks | L4 24GB | ₹49.00 | hourly | yes | quoted | 2026-12-10 | [link](https://www.e2enetworks.com/pricing) |
| E2E Networks | L40S 48GB | ₹102.00 | hourly | yes | quoted | 2026-12-10 | [link](https://www.e2enetworks.com/pricing) |
| E2E Networks | A100 80GB | ₹189.00 | hourly | yes | quoted | 2026-12-10 | [link](https://www.e2enetworks.com/pricing) |
| E2E Networks | H100 80GB | ₹379.05 | hourly | yes | quoted | 2026-12-10 | [link](https://www.e2enetworks.com/pricing) |
| E2E Networks | H100 80GB | ₹347.70 | monthly | yes | quoted | 2026-12-10 | [link](https://www.e2enetworks.com/pricing) |
| E2E Networks | A100 80GB | ₹66.00 | hourly | yes | quoted | 2026-12-14 | [link](https://www.e2enetworks.com/pricing) |
| E2E Networks | H100 80GB | ₹70.00 | hourly | yes | quoted | 2026-12-14 | [link](https://www.e2enetworks.com/pricing) |
| E2E Networks | T4 16GB | ₹30.00 | hourly | yes | quoted | 2026-12-10 | [link](https://www.e2enetworks.com/pricing) |
| Yotta Shakti Cloud | L40S 48GB | ₹302.00 | hourly | yes | quoted | 2026-12-14 | [link](https://shakticloud.ai/pricing.html) |
| Yotta Shakti Cloud | L40S 48GB | ₹247.39 | monthly | yes | quoted | 2026-12-14 | [link](https://shakticloud.ai/pricing.html) |
| Yotta Shakti Cloud | L40S 48GB | ₹217.00 | monthly | yes | quoted | 2026-12-14 | [link](https://shakticloud.ai/pricing.html) |
| Yotta Shakti Cloud | H100 80GB | ₹545.47 | monthly | yes | quoted | 2026-12-14 | [link](https://shakticloud.ai/pricing.html) |
| GCP asia-south1 | L4 24GB (g2-standard-4) | ₹68.24 | hourly | yes | quoted | 2026-01-15 | [link](https://calculator.holori.com/gcp/vm/g2-standard-4/asia-south1) |
| GCP asia-south1 | L4 24GB (g2-standard-4) | ₹59.75 | hourly | yes | quoted | 2026-01-15 | [link](https://calculator.holori.com/gcp/vm/g2-standard-4/asia-south1) |
| AWS ap-south-1 | L4 24GB (g6.xlarge) | ₹89.64 | hourly | yes | quoted | 2026-12-14 | [link](https://www.doit.com/compute/spot/ap-south-1/g6.xlarge) |
| AWS ap-south-1 | L4 24GB (g6.xlarge) | ₹41.74 | hourly | yes | quoted | 2026-12-14 | [link](https://www.doit.com/compute/spot/ap-south-1/g6.xlarge) |
| Azure East US (no India price found) | T4 16GB (NC4as_T4_v3) | ₹48.79 | hourly | no | quoted | 2026-12-13 | [link](https://instances.vantage.sh/azure/vm/nc4ast4-v3) |
| RunPod Secure Cloud | L4 24GB | ₹64.00 | hourly | no | quoted | 2026-12-14 | [link](https://www.runpod.io/gpu-pricing) |
| RunPod Secure Cloud | RTX 4090 24GB | ₹82.56 | hourly | no | quoted | 2026-12-14 | [link](https://www.runpod.io/gpu-pricing) |
| RunPod Secure Cloud | L40S 48GB | ₹101.11 | hourly | no | quoted | 2026-12-14 | [link](https://www.runpod.io/gpu-pricing) |
| RunPod Secure Cloud | H100 80GB PCIe | ₹268.08 | hourly | no | quoted | 2026-12-14 | [link](https://www.runpod.io/gpu-pricing) |
| RunPod Serverless | L4 24GB | ₹69.57 | per_second | no | quoted | 2026-12-14 | [link](https://www.runpod.io/gpu-pricing) |
| RunPod Serverless | L40S 48GB | ₹175.32 | per_second | no | quoted | 2026-12-14 | [link](https://www.runpod.io/gpu-pricing) |
| Vast.ai | L4 24GB | ₹30.61 | hourly | no | quoted | 2026-11-16 | [link](https://markaicode.com/pricing/vast-ai-pricing/) |
| Vast.ai | RTX 4090 24GB | ₹46.38 | hourly | no | quoted | 2026-11-16 | [link](https://markaicode.com/pricing/vast-ai-pricing/) |
| Vast.ai | H100 80GB SXM | ₹179.03 | hourly | no | quoted | 2026-11-16 | [link](https://markaicode.com/pricing/vast-ai-pricing/) |

#### Telephony offers

| Provider | Rate ₹/min | Pulse | Number ₹/month | Effective ₹/min at 1.5-min calls | at 4-min calls | Label | As of | Source |
|---|---|---|---|---|---|---|---|---|
| Plivo Zentrunk (India) | ₹0.38 | 30 s | ₹200 | ₹0.44 | ₹0.40 | quoted | 2026-12-14 | [link](https://www.plivo.com/sip-trunking/pricing/in/) |
| Vobiz (resold by Sarvam) | ₹0.40 | 30 s | ₹59 | ₹0.47 | ₹0.43 | quoted | 2026-12-14 | [link](https://docs.sarvam.ai/voice-agents/pricing) |
| Edesy SIP trunk | ₹0.50 | 60 s | ₹200 | ₹0.67 | ₹0.56 | quoted | 2026-12 | [link](https://edesy.in/blog/sip-trunk-providers-india-ai-calling-2026) |
| Exotel (outbound, national) | ₹1.15 | 60 s | ₹750 | ₹1.53 | ₹1.29 | quoted | 2026-06 | [link](https://www.cloudtalk.io/blog/exotel-pricing/) |
| Twilio Elastic SIP (India termination) | ₹6.11 | 60 s | ₹0 | ₹8.15 | ₹6.87 | quoted | 2026-10 | [link](https://www.twilio.com/en-us/sip-trunking/pricing/in) |

#### Headline: shortlisted stacks, 1.5-minute average call, mid calls/GPU

| GPU offer | Min/month | Strategy | Peak GPUs | GPU util. | GPU ₹/min | CPU+storage ₹/min | Telephony ₹/min | Variable COGS ₹/min | Fixed platform ₹/min | Total ₹/min |
|---|---|---|---|---|---|---|---|---|---|---|
| E2E Networks L4 24GB | 1,000 | always_on | 1 | 0% | ₹35.28 | ₹13.25 | ₹0.67 | ₹49.20 | ₹27.00 | ₹76.20 |
| E2E Networks L4 24GB | 10,000 | always_on | 1 | 3% | ₹3.53 | ₹1.33 | ₹0.51 | ₹5.36 | ₹2.70 | ₹8.06 |
| E2E Networks L4 24GB | 1,00,000 | autoscale | 2 | 23% | ₹0.48 | ₹0.13 | ₹0.51 | ₹1.12 | ₹0.27 | ₹1.39 |
| E2E Networks L4 24GB | 10,00,000 | autoscale | 11 | 66% | ₹0.16 | ₹0.01 | ₹0.51 | ₹0.69 | ₹0.03 | ₹0.71 |
| E2E Networks L40S 48GB | 1,000 | always_on | 1 | 0% | ₹73.44 | ₹13.25 | ₹0.67 | ₹87.36 | ₹27.00 | ₹114.36 |
| E2E Networks L40S 48GB | 10,000 | always_on | 1 | 1% | ₹7.34 | ₹1.33 | ₹0.51 | ₹9.18 | ₹2.70 | ₹11.88 |
| E2E Networks L40S 48GB | 1,00,000 | always_on | 1 | 14% | ₹0.73 | ₹0.13 | ₹0.51 | ₹1.38 | ₹0.27 | ₹1.65 |
| E2E Networks L40S 48GB | 10,00,000 | autoscale | 5 | 54% | ₹0.19 | ₹0.01 | ₹0.51 | ₹0.71 | ₹0.03 | ₹0.74 |
| E2E Networks H100 80GB (on-demand) | 1,000 | always_on | 1 | 0% | ₹272.92 | ₹13.25 | ₹0.67 | ₹286.83 | ₹27.00 | ₹313.83 |
| E2E Networks H100 80GB (on-demand) | 10,000 | always_on | 1 | 1% | ₹27.29 | ₹1.33 | ₹0.51 | ₹29.13 | ₹2.70 | ₹31.83 |
| E2E Networks H100 80GB (on-demand) | 1,00,000 | always_on | 1 | 5% | ₹2.73 | ₹0.13 | ₹0.51 | ₹3.37 | ₹0.27 | ₹3.64 |
| E2E Networks H100 80GB (on-demand) | 10,00,000 | autoscale | 2 | 40% | ₹0.38 | ₹0.01 | ₹0.51 | ₹0.90 | ₹0.03 | ₹0.93 |
| Yotta Shakti Cloud L40S 48GB (4-GPU cluster) | 1,000 | always_on | 4 | 0% | ₹624.96 | ₹13.25 | ₹0.67 | ₹638.88 | ₹27.00 | ₹665.88 |
| Yotta Shakti Cloud L40S 48GB (4-GPU cluster) | 10,000 | always_on | 4 | 0% | ₹62.50 | ₹1.33 | ₹0.51 | ₹64.33 | ₹2.70 | ₹67.03 |
| Yotta Shakti Cloud L40S 48GB (4-GPU cluster) | 1,00,000 | always_on | 4 | 3% | ₹6.25 | ₹0.13 | ₹0.51 | ₹6.89 | ₹0.27 | ₹7.16 |
| Yotta Shakti Cloud L40S 48GB (4-GPU cluster) | 10,00,000 | always_on | 5 | 27% | ₹0.78 | ₹0.01 | ₹0.51 | ₹1.30 | ₹0.03 | ₹1.33 |
| GCP asia-south1 L4 24GB (g2-standard-4) (on-demand) | 1,000 | always_on | 1 | 0% | ₹49.13 | ₹13.25 | ₹0.67 | ₹63.05 | ₹27.00 | ₹90.05 |
| GCP asia-south1 L4 24GB (g2-standard-4) (on-demand) | 10,000 | always_on | 1 | 3% | ₹4.91 | ₹1.33 | ₹0.51 | ₹6.75 | ₹2.70 | ₹9.45 |
| GCP asia-south1 L4 24GB (g2-standard-4) (on-demand) | 1,00,000 | autoscale | 2 | 23% | ₹0.66 | ₹0.13 | ₹0.51 | ₹1.30 | ₹0.27 | ₹1.57 |
| GCP asia-south1 L4 24GB (g2-standard-4) (on-demand) | 10,00,000 | autoscale | 11 | 66% | ₹0.23 | ₹0.01 | ₹0.51 | ₹0.75 | ₹0.03 | ₹0.78 |
| AWS ap-south-1 L4 24GB (g6.xlarge) (spot) | 1,000 | always_on | 1 | 0% | ₹30.05 | ₹13.25 | ₹0.67 | ₹43.97 | ₹27.00 | ₹70.97 |
| AWS ap-south-1 L4 24GB (g6.xlarge) (spot) | 10,000 | always_on | 1 | 3% | ₹3.01 | ₹1.33 | ₹0.51 | ₹4.84 | ₹2.70 | ₹7.54 |
| AWS ap-south-1 L4 24GB (g6.xlarge) (spot) | 1,00,000 | autoscale | 2 | 23% | ₹0.41 | ₹0.13 | ₹0.51 | ₹1.05 | ₹0.27 | ₹1.32 |
| AWS ap-south-1 L4 24GB (g6.xlarge) (spot) | 10,00,000 | autoscale | 11 | 66% | ₹0.14 | ₹0.01 | ₹0.51 | ₹0.66 | ₹0.03 | ₹0.69 |
| RunPod Serverless L4 24GB (serverless) | 1,000 | serverless | 1 | 11% | ₹1.39 | ₹13.25 | ₹0.67 | ₹15.30 | ₹27.00 | ₹42.30 |
| RunPod Serverless L4 24GB (serverless) | 10,000 | serverless | 1 | 14% | ₹1.13 | ₹1.33 | ₹0.51 | ₹2.96 | ₹2.70 | ₹5.66 |
| RunPod Serverless L4 24GB (serverless) | 1,00,000 | serverless | 2 | 42% | ₹0.37 | ₹0.13 | ₹0.51 | ₹1.01 | ₹0.27 | ₹1.28 |
| RunPod Serverless L4 24GB (serverless) | 10,00,000 | serverless | 11 | 76% | ₹0.20 | ₹0.01 | ₹0.51 | ₹0.73 | ₹0.03 | ₹0.75 |
| Vast.ai RTX 4090 24GB (median) | 1,000 | always_on | 1 | 0% | ₹33.39 | ₹13.25 | ₹0.67 | ₹47.31 | ₹27.00 | ₹74.31 |
| Vast.ai RTX 4090 24GB (median) | 10,000 | always_on | 1 | 2% | ₹3.34 | ₹1.33 | ₹0.51 | ₹5.17 | ₹2.70 | ₹7.87 |
| Vast.ai RTX 4090 24GB (median) | 1,00,000 | autoscale | 2 | 20% | ₹0.42 | ₹0.13 | ₹0.51 | ₹1.06 | ₹0.27 | ₹1.33 |
| Vast.ai RTX 4090 24GB (median) | 10,00,000 | autoscale | 9 | 63% | ₹0.13 | ₹0.01 | ₹0.51 | ₹0.65 | ₹0.03 | ₹0.68 |

#### Headline: shortlisted stacks, 4.0-minute average call, mid calls/GPU

| GPU offer | Min/month | Strategy | Peak GPUs | GPU util. | GPU ₹/min | CPU+storage ₹/min | Telephony ₹/min | Variable COGS ₹/min | Fixed platform ₹/min | Total ₹/min |
|---|---|---|---|---|---|---|---|---|---|---|
| E2E Networks L4 24GB | 1,000 | always_on | 1 | 0% | ₹35.28 | ₹13.25 | ₹0.63 | ₹49.16 | ₹27.00 | ₹76.16 |
| E2E Networks L4 24GB | 10,000 | always_on | 1 | 3% | ₹3.53 | ₹1.33 | ₹0.47 | ₹5.32 | ₹2.70 | ₹8.02 |
| E2E Networks L4 24GB | 1,00,000 | autoscale | 2 | 22% | ₹0.48 | ₹0.13 | ₹0.47 | ₹1.08 | ₹0.27 | ₹1.35 |
| E2E Networks L4 24GB | 10,00,000 | autoscale | 11 | 64% | ₹0.16 | ₹0.01 | ₹0.47 | ₹0.65 | ₹0.03 | ₹0.67 |
| E2E Networks L40S 48GB | 1,000 | always_on | 1 | 0% | ₹73.44 | ₹13.25 | ₹0.63 | ₹87.32 | ₹27.00 | ₹114.32 |
| E2E Networks L40S 48GB | 10,000 | always_on | 1 | 1% | ₹7.34 | ₹1.33 | ₹0.47 | ₹9.14 | ₹2.70 | ₹11.84 |
| E2E Networks L40S 48GB | 1,00,000 | always_on | 1 | 13% | ₹0.73 | ₹0.13 | ₹0.47 | ₹1.34 | ₹0.27 | ₹1.61 |
| E2E Networks L40S 48GB | 10,00,000 | autoscale | 5 | 53% | ₹0.18 | ₹0.01 | ₹0.47 | ₹0.67 | ₹0.03 | ₹0.69 |
| E2E Networks H100 80GB (on-demand) | 1,000 | always_on | 1 | 0% | ₹272.92 | ₹13.25 | ₹0.63 | ₹286.79 | ₹27.00 | ₹313.79 |
| E2E Networks H100 80GB (on-demand) | 10,000 | always_on | 1 | 1% | ₹27.29 | ₹1.33 | ₹0.47 | ₹29.09 | ₹2.70 | ₹31.79 |
| E2E Networks H100 80GB (on-demand) | 1,00,000 | always_on | 1 | 5% | ₹2.73 | ₹0.13 | ₹0.47 | ₹3.33 | ₹0.27 | ₹3.60 |
| E2E Networks H100 80GB (on-demand) | 10,00,000 | autoscale | 2 | 38% | ₹0.38 | ₹0.01 | ₹0.47 | ₹0.86 | ₹0.03 | ₹0.89 |
| Yotta Shakti Cloud L40S 48GB (4-GPU cluster) | 1,000 | always_on | 4 | 0% | ₹624.96 | ₹13.25 | ₹0.63 | ₹638.84 | ₹27.00 | ₹665.84 |
| Yotta Shakti Cloud L40S 48GB (4-GPU cluster) | 10,000 | always_on | 4 | 0% | ₹62.50 | ₹1.33 | ₹0.47 | ₹64.29 | ₹2.70 | ₹66.99 |
| Yotta Shakti Cloud L40S 48GB (4-GPU cluster) | 1,00,000 | always_on | 4 | 3% | ₹6.25 | ₹0.13 | ₹0.47 | ₹6.85 | ₹0.27 | ₹7.12 |
| Yotta Shakti Cloud L40S 48GB (4-GPU cluster) | 10,00,000 | always_on | 5 | 26% | ₹0.78 | ₹0.01 | ₹0.47 | ₹1.26 | ₹0.03 | ₹1.29 |
| GCP asia-south1 L4 24GB (g2-standard-4) (on-demand) | 1,000 | always_on | 1 | 0% | ₹49.13 | ₹13.25 | ₹0.63 | ₹63.01 | ₹27.00 | ₹90.01 |
| GCP asia-south1 L4 24GB (g2-standard-4) (on-demand) | 10,000 | always_on | 1 | 3% | ₹4.91 | ₹1.33 | ₹0.47 | ₹6.71 | ₹2.70 | ₹9.41 |
| GCP asia-south1 L4 24GB (g2-standard-4) (on-demand) | 1,00,000 | autoscale | 2 | 22% | ₹0.66 | ₹0.13 | ₹0.47 | ₹1.27 | ₹0.27 | ₹1.54 |
| GCP asia-south1 L4 24GB (g2-standard-4) (on-demand) | 10,00,000 | autoscale | 11 | 64% | ₹0.23 | ₹0.01 | ₹0.47 | ₹0.71 | ₹0.03 | ₹0.74 |
| AWS ap-south-1 L4 24GB (g6.xlarge) (spot) | 1,000 | always_on | 1 | 0% | ₹30.05 | ₹13.25 | ₹0.63 | ₹43.93 | ₹27.00 | ₹70.93 |
| AWS ap-south-1 L4 24GB (g6.xlarge) (spot) | 10,000 | always_on | 1 | 3% | ₹3.01 | ₹1.33 | ₹0.47 | ₹4.80 | ₹2.70 | ₹7.50 |
| AWS ap-south-1 L4 24GB (g6.xlarge) (spot) | 1,00,000 | autoscale | 2 | 22% | ₹0.41 | ₹0.13 | ₹0.47 | ₹1.01 | ₹0.27 | ₹1.28 |
| AWS ap-south-1 L4 24GB (g6.xlarge) (spot) | 10,00,000 | autoscale | 11 | 64% | ₹0.14 | ₹0.01 | ₹0.47 | ₹0.62 | ₹0.03 | ₹0.65 |
| RunPod Serverless L4 24GB (serverless) | 1,000 | serverless | 1 | 11% | ₹1.33 | ₹13.25 | ₹0.63 | ₹15.21 | ₹27.00 | ₹42.21 |
| RunPod Serverless L4 24GB (serverless) | 10,000 | serverless | 1 | 14% | ₹1.09 | ₹1.33 | ₹0.47 | ₹2.89 | ₹2.70 | ₹5.59 |
| RunPod Serverless L4 24GB (serverless) | 1,00,000 | serverless | 2 | 41% | ₹0.36 | ₹0.13 | ₹0.47 | ₹0.96 | ₹0.27 | ₹1.23 |
| RunPod Serverless L4 24GB (serverless) | 10,00,000 | serverless | 11 | 76% | ₹0.20 | ₹0.01 | ₹0.47 | ₹0.68 | ₹0.03 | ₹0.71 |
| Vast.ai RTX 4090 24GB (median) | 1,000 | always_on | 1 | 0% | ₹33.39 | ₹13.25 | ₹0.63 | ₹47.27 | ₹27.00 | ₹74.27 |
| Vast.ai RTX 4090 24GB (median) | 10,000 | always_on | 1 | 2% | ₹3.34 | ₹1.33 | ₹0.47 | ₹5.13 | ₹2.70 | ₹7.83 |
| Vast.ai RTX 4090 24GB (median) | 1,00,000 | autoscale | 2 | 19% | ₹0.42 | ₹0.13 | ₹0.47 | ₹1.02 | ₹0.27 | ₹1.29 |
| Vast.ai RTX 4090 24GB (median) | 10,00,000 | autoscale | 9 | 61% | ₹0.13 | ₹0.01 | ₹0.47 | ₹0.61 | ₹0.03 | ₹0.64 |

#### All GPU offers, 1.5-minute calls, mid calls/GPU: total ₹/min (GPU ₹/min)

| GPU offer | India | 1,000 min | 10,000 min | 1,00,000 min | 10,00,000 min |
|---|---|---|---|---|---|
| E2E Networks L4 24GB | yes | ₹76.20 (₹35.28) | ₹8.06 (₹3.53) | ₹1.39 (₹0.48) | ₹0.71 (₹0.16) |
| E2E Networks L40S 48GB | yes | ₹114.36 (₹73.44) | ₹11.88 (₹7.34) | ₹1.65 (₹0.73) | ₹0.74 (₹0.19) |
| E2E Networks A100 80GB | yes | ₹177.00 (₹136.08) | ₹18.14 (₹13.61) | ₹2.27 (₹1.36) | ₹0.83 (₹0.28) |
| E2E Networks H100 80GB (on-demand) | yes | ₹313.83 (₹272.92) | ₹31.83 (₹27.29) | ₹3.64 (₹2.73) | ₹0.93 (₹0.38) |
| E2E Networks H100 80GB (committed) | yes | ₹291.26 (₹250.34) | ₹29.57 (₹25.03) | ₹3.42 (₹2.50) | ₹1.05 (₹0.50) |
| E2E Networks A100 80GB (spot) | yes | ₹88.44 (₹47.52) | ₹9.29 (₹4.75) | ₹1.39 (₹0.48) | ₹0.65 (₹0.10) |
| E2E Networks H100 80GB (spot) | yes | ₹91.32 (₹50.40) | ₹9.57 (₹5.04) | ₹1.42 (₹0.50) | ₹0.62 (₹0.07) |
| E2E Networks T4 16GB | yes | ₹62.52 (₹21.60) | ₹6.69 (₹2.16) | ₹1.33 (₹0.42) | ₹0.74 (₹0.19) |
| Yotta Shakti Cloud L40S 48GB (on-demand VM) | yes | ₹258.36 (₹217.44) | ₹26.28 (₹21.74) | ₹3.09 (₹2.17) | ₹1.10 (₹0.55) |
| Yotta Shakti Cloud L40S 48GB (reserved VM) | yes | ₹219.04 (₹178.12) | ₹22.35 (₹17.81) | ₹2.69 (₹1.78) | ₹1.44 (₹0.89) |
| Yotta Shakti Cloud L40S 48GB (4-GPU cluster) | yes | ₹665.88 (₹624.96) | ₹67.03 (₹62.50) | ₹7.16 (₹6.25) | ₹1.33 (₹0.78) |
| Yotta Shakti Cloud H100 80GB (reserved VM) | yes | ₹433.66 (₹392.74) | ₹43.81 (₹39.27) | ₹4.84 (₹3.93) | ₹1.33 (₹0.79) |
| GCP asia-south1 L4 24GB (g2-standard-4) (on-demand) | yes | ₹90.05 (₹49.13) | ₹9.45 (₹4.91) | ₹1.57 (₹0.66) | ₹0.78 (₹0.23) |
| GCP asia-south1 L4 24GB (g2-standard-4) (spot) | yes | ₹83.94 (₹43.02) | ₹8.84 (₹4.30) | ₹1.49 (₹0.58) | ₹0.75 (₹0.20) |
| AWS ap-south-1 L4 24GB (g6.xlarge) (on-demand) | yes | ₹105.46 (₹64.54) | ₹10.99 (₹6.45) | ₹1.78 (₹0.87) | ₹0.85 (₹0.30) |
| AWS ap-south-1 L4 24GB (g6.xlarge) (spot) | yes | ₹70.97 (₹30.05) | ₹7.54 (₹3.01) | ₹1.32 (₹0.41) | ₹0.69 (₹0.14) |
| Azure East US (no India price found) T4 16GB (NC4as_T4_v3) | no | ₹76.05 (₹35.13) | ₹8.05 (₹3.51) | ₹1.60 (₹0.69) | ₹0.86 (₹0.32) |
| RunPod Secure Cloud L4 24GB | no | ₹87.00 (₹46.08) | ₹9.14 (₹4.61) | ₹1.53 (₹0.62) | ₹0.76 (₹0.22) |
| RunPod Secure Cloud RTX 4090 24GB | no | ₹100.36 (₹59.44) | ₹10.48 (₹5.94) | ₹1.65 (₹0.74) | ₹0.78 (₹0.23) |
| RunPod Secure Cloud L40S 48GB | no | ₹113.72 (₹72.80) | ₹11.81 (₹7.28) | ₹1.64 (₹0.73) | ₹0.73 (₹0.18) |
| RunPod Secure Cloud H100 80GB PCIe | no | ₹233.93 (₹193.02) | ₹23.84 (₹19.30) | ₹2.84 (₹1.93) | ₹0.82 (₹0.27) |
| RunPod Serverless L4 24GB (serverless) | no | ₹42.30 (₹1.39) | ₹5.66 (₹1.13) | ₹1.28 (₹0.37) | ₹0.75 (₹0.20) |
| RunPod Serverless L40S 48GB (serverless) | no | ₹44.41 (₹3.50) | ₹7.37 (₹2.84) | ₹1.78 (₹0.87) | ₹0.82 (₹0.27) |
| Vast.ai L4 24GB (median) | no | ₹62.96 (₹22.04) | ₹6.74 (₹2.20) | ₹1.21 (₹0.30) | ₹0.65 (₹0.10) |
| Vast.ai RTX 4090 24GB (median) | no | ₹74.31 (₹33.39) | ₹7.87 (₹3.34) | ₹1.33 (₹0.42) | ₹0.68 (₹0.13) |
| Vast.ai H100 80GB SXM (median) | no | ₹169.82 (₹128.90) | ₹17.42 (₹12.89) | ₹2.20 (₹1.29) | ₹0.73 (₹0.18) |

#### All GPU offers, 4.0-minute calls, mid calls/GPU: total ₹/min (GPU ₹/min)

| GPU offer | India | 1,000 min | 10,000 min | 1,00,000 min | 10,00,000 min |
|---|---|---|---|---|---|
| E2E Networks L4 24GB | yes | ₹76.16 (₹35.28) | ₹8.02 (₹3.53) | ₹1.35 (₹0.48) | ₹0.67 (₹0.16) |
| E2E Networks L40S 48GB | yes | ₹114.32 (₹73.44) | ₹11.84 (₹7.34) | ₹1.61 (₹0.73) | ₹0.69 (₹0.18) |
| E2E Networks A100 80GB | yes | ₹176.96 (₹136.08) | ₹18.10 (₹13.61) | ₹2.23 (₹1.36) | ₹0.78 (₹0.27) |
| E2E Networks H100 80GB (on-demand) | yes | ₹313.79 (₹272.92) | ₹31.79 (₹27.29) | ₹3.60 (₹2.73) | ₹0.89 (₹0.38) |
| E2E Networks H100 80GB (committed) | yes | ₹291.22 (₹250.34) | ₹29.53 (₹25.03) | ₹3.38 (₹2.50) | ₹1.01 (₹0.50) |
| E2E Networks A100 80GB (spot) | yes | ₹88.40 (₹47.52) | ₹9.25 (₹4.75) | ₹1.35 (₹0.48) | ₹0.61 (₹0.10) |
| E2E Networks H100 80GB (spot) | yes | ₹91.28 (₹50.40) | ₹9.53 (₹5.04) | ₹1.38 (₹0.50) | ₹0.58 (₹0.07) |
| E2E Networks T4 16GB | yes | ₹62.48 (₹21.60) | ₹6.65 (₹2.16) | ₹1.29 (₹0.42) | ₹0.70 (₹0.19) |
| Yotta Shakti Cloud L40S 48GB (on-demand VM) | yes | ₹258.32 (₹217.44) | ₹26.24 (₹21.74) | ₹3.05 (₹2.17) | ₹1.05 (₹0.54) |
| Yotta Shakti Cloud L40S 48GB (reserved VM) | yes | ₹219.00 (₹178.12) | ₹22.31 (₹17.81) | ₹2.65 (₹1.78) | ₹1.40 (₹0.89) |
| Yotta Shakti Cloud L40S 48GB (4-GPU cluster) | yes | ₹665.84 (₹624.96) | ₹66.99 (₹62.50) | ₹7.12 (₹6.25) | ₹1.29 (₹0.78) |
| Yotta Shakti Cloud H100 80GB (reserved VM) | yes | ₹433.62 (₹392.74) | ₹43.77 (₹39.27) | ₹4.80 (₹3.93) | ₹1.30 (₹0.79) |
| GCP asia-south1 L4 24GB (g2-standard-4) (on-demand) | yes | ₹90.01 (₹49.13) | ₹9.41 (₹4.91) | ₹1.54 (₹0.66) | ₹0.74 (₹0.23) |
| GCP asia-south1 L4 24GB (g2-standard-4) (spot) | yes | ₹83.90 (₹43.02) | ₹8.80 (₹4.30) | ₹1.45 (₹0.58) | ₹0.71 (₹0.20) |
| AWS ap-south-1 L4 24GB (g6.xlarge) (on-demand) | yes | ₹105.42 (₹64.54) | ₹10.95 (₹6.45) | ₹1.74 (₹0.87) | ₹0.81 (₹0.30) |
| AWS ap-south-1 L4 24GB (g6.xlarge) (spot) | yes | ₹70.93 (₹30.05) | ₹7.50 (₹3.01) | ₹1.28 (₹0.41) | ₹0.65 (₹0.14) |
| Azure East US (no India price found) T4 16GB (NC4as_T4_v3) | no | ₹76.01 (₹35.13) | ₹8.01 (₹3.51) | ₹1.56 (₹0.69) | ₹0.82 (₹0.31) |
| RunPod Secure Cloud L4 24GB | no | ₹86.96 (₹46.08) | ₹9.10 (₹4.61) | ₹1.49 (₹0.62) | ₹0.72 (₹0.21) |
| RunPod Secure Cloud RTX 4090 24GB | no | ₹100.32 (₹59.44) | ₹10.44 (₹5.94) | ₹1.61 (₹0.74) | ₹0.74 (₹0.23) |
| RunPod Secure Cloud L40S 48GB | no | ₹113.68 (₹72.80) | ₹11.77 (₹7.28) | ₹1.60 (₹0.73) | ₹0.69 (₹0.18) |
| RunPod Secure Cloud H100 80GB PCIe | no | ₹233.90 (₹193.02) | ₹23.80 (₹19.30) | ₹2.80 (₹1.93) | ₹0.78 (₹0.27) |
| RunPod Serverless L4 24GB (serverless) | no | ₹42.21 (₹1.33) | ₹5.59 (₹1.09) | ₹1.23 (₹0.36) | ₹0.71 (₹0.20) |
| RunPod Serverless L40S 48GB (serverless) | no | ₹44.24 (₹3.36) | ₹7.25 (₹2.75) | ₹1.73 (₹0.86) | ₹0.77 (₹0.26) |
| Vast.ai L4 24GB (median) | no | ₹62.92 (₹22.04) | ₹6.70 (₹2.20) | ₹1.17 (₹0.30) | ₹0.61 (₹0.10) |
| Vast.ai RTX 4090 24GB (median) | no | ₹74.27 (₹33.39) | ₹7.83 (₹3.34) | ₹1.29 (₹0.42) | ₹0.64 (₹0.13) |
| Vast.ai H100 80GB SXM (median) | no | ₹169.78 (₹128.90) | ₹17.38 (₹12.89) | ₹2.16 (₹1.29) | ₹0.69 (₹0.18) |

#### GPU ₹ per served minute: E2E Networks L4 24GB at ₹49.00/h

| Calls/GPU \ utilization | 20% | 35% | 50% | 65% | 80% |
|---|---|---|---|---|---|
| 1 | ₹4.08 | ₹2.33 | ₹1.63 | ₹1.26 | ₹1.02 |
| 2 | ₹2.04 | ₹1.17 | ₹0.82 | ₹0.63 | ₹0.51 |
| 4 | ₹1.02 | ₹0.58 | ₹0.41 | ₹0.31 | ₹0.26 |
| 6 | ₹0.68 | ₹0.39 | ₹0.27 | ₹0.21 | ₹0.17 |
| 8 | ₹0.51 | ₹0.29 | ₹0.20 | ₹0.16 | ₹0.13 |
| 10 | ₹0.41 | ₹0.23 | ₹0.16 | ₹0.13 | ₹0.10 |
| 14 | ₹0.29 | ₹0.17 | ₹0.12 | ₹0.09 | ₹0.07 |
| 18 | ₹0.23 | ₹0.13 | ₹0.09 | ₹0.07 | ₹0.06 |

#### GPU ₹ per served minute: E2E Networks L40S 48GB at ₹102.00/h

| Calls/GPU \ utilization | 20% | 35% | 50% | 65% | 80% |
|---|---|---|---|---|---|
| 1 | ₹8.50 | ₹4.86 | ₹3.40 | ₹2.62 | ₹2.12 |
| 2 | ₹4.25 | ₹2.43 | ₹1.70 | ₹1.31 | ₹1.06 |
| 4 | ₹2.12 | ₹1.21 | ₹0.85 | ₹0.65 | ₹0.53 |
| 6 | ₹1.42 | ₹0.81 | ₹0.57 | ₹0.44 | ₹0.35 |
| 8 | ₹1.06 | ₹0.61 | ₹0.42 | ₹0.33 | ₹0.27 |
| 10 | ₹0.85 | ₹0.49 | ₹0.34 | ₹0.26 | ₹0.21 |
| 14 | ₹0.61 | ₹0.35 | ₹0.24 | ₹0.19 | ₹0.15 |
| 18 | ₹0.47 | ₹0.27 | ₹0.19 | ₹0.15 | ₹0.12 |
| 25 | ₹0.34 | ₹0.19 | ₹0.14 | ₹0.10 | ₹0.08 |
| 30 | ₹0.28 | ₹0.16 | ₹0.11 | ₹0.09 | ₹0.07 |
| 45 | ₹0.19 | ₹0.11 | ₹0.08 | ₹0.06 | ₹0.05 |

#### GPU ₹ per served minute: E2E Networks H100 80GB at ₹379.05/h

| Calls/GPU \ utilization | 20% | 35% | 50% | 65% | 80% |
|---|---|---|---|---|---|
| 1 | ₹31.59 | ₹18.05 | ₹12.63 | ₹9.72 | ₹7.90 |
| 2 | ₹15.79 | ₹9.03 | ₹6.32 | ₹4.86 | ₹3.95 |
| 4 | ₹7.90 | ₹4.51 | ₹3.16 | ₹2.43 | ₹1.97 |
| 6 | ₹5.26 | ₹3.01 | ₹2.11 | ₹1.62 | ₹1.32 |
| 8 | ₹3.95 | ₹2.26 | ₹1.58 | ₹1.21 | ₹0.99 |
| 10 | ₹3.16 | ₹1.80 | ₹1.26 | ₹0.97 | ₹0.79 |
| 14 | ₹2.26 | ₹1.29 | ₹0.90 | ₹0.69 | ₹0.56 |
| 18 | ₹1.75 | ₹1.00 | ₹0.70 | ₹0.54 | ₹0.44 |
| 25 | ₹1.26 | ₹0.72 | ₹0.51 | ₹0.39 | ₹0.32 |
| 30 | ₹1.05 | ₹0.60 | ₹0.42 | ₹0.32 | ₹0.26 |
| 45 | ₹0.70 | ₹0.40 | ₹0.28 | ₹0.22 | ₹0.18 |
| 70 | ₹0.45 | ₹0.26 | ₹0.18 | ₹0.14 | ₹0.11 |

#### Calls-per-GPU sensitivity at 1,00,000 min/month, 1.5-min calls: total ₹/min

| GPU offer | Low calls/GPU | Mid | High |
|---|---|---|---|
| E2E Networks L4 24GB | ₹1.60 (GPU ₹0.69, 32%) | ₹1.39 (GPU ₹0.48, 23%) | ₹1.26 (GPU ₹0.35, 18%) |
| E2E Networks L40S 48GB | ₹1.83 (GPU ₹0.91, 20%) | ₹1.65 (GPU ₹0.73, 14%) | ₹1.65 (GPU ₹0.73, 8%) |
| E2E Networks H100 80GB (on-demand) | ₹3.64 (GPU ₹2.73, 10%) | ₹3.64 (GPU ₹2.73, 5%) | ₹3.64 (GPU ₹2.73, 4%) |
| Yotta Shakti Cloud L40S 48GB (4-GPU cluster) | ₹7.16 (GPU ₹6.25, 6%) | ₹7.16 (GPU ₹6.25, 3%) | ₹7.16 (GPU ₹6.25, 2%) |
| GCP asia-south1 L4 24GB (g2-standard-4) (on-demand) | ₹1.87 (GPU ₹0.96, 32%) | ₹1.57 (GPU ₹0.66, 23%) | ₹1.40 (GPU ₹0.49, 18%) |
| AWS ap-south-1 L4 24GB (g6.xlarge) (spot) | ₹1.50 (GPU ₹0.59, 32%) | ₹1.32 (GPU ₹0.41, 23%) | ₹1.21 (GPU ₹0.30, 18%) |
| RunPod Serverless L4 24GB (serverless) | ₹1.42 (GPU ₹0.51, 61%) | ₹1.28 (GPU ₹0.37, 42%) | ₹1.26 (GPU ₹0.34, 26%) |
| Vast.ai RTX 4090 24GB (median) | ₹1.47 (GPU ₹0.56, 29%) | ₹1.33 (GPU ₹0.42, 20%) | ₹1.25 (GPU ₹0.33, 15%) |

#### Calls-per-GPU sensitivity at 10,00,000 min/month, 1.5-min calls: total ₹/min

| GPU offer | Low calls/GPU | Mid | High |
|---|---|---|---|
| E2E Networks L4 24GB | ₹0.87 (GPU ₹0.32, 69%) | ₹0.71 (GPU ₹0.16, 66%) | ₹0.66 (GPU ₹0.11, 59%) |
| E2E Networks L40S 48GB | ₹0.84 (GPU ₹0.29, 63%) | ₹0.74 (GPU ₹0.19, 54%) | ₹0.68 (GPU ₹0.13, 48%) |
| E2E Networks H100 80GB (on-demand) | ₹1.11 (GPU ₹0.56, 48%) | ₹0.93 (GPU ₹0.38, 40%) | ₹0.89 (GPU ₹0.34, 28%) |
| Yotta Shakti Cloud L40S 48GB (4-GPU cluster) | ₹1.96 (GPU ₹1.41, 27%) | ₹1.33 (GPU ₹0.78, 27%) | ₹1.17 (GPU ₹0.62, 21%) |
| GCP asia-south1 L4 24GB (g2-standard-4) (on-demand) | ₹0.99 (GPU ₹0.44, 69%) | ₹0.78 (GPU ₹0.23, 66%) | ₹0.70 (GPU ₹0.15, 59%) |
| AWS ap-south-1 L4 24GB (g6.xlarge) (spot) | ₹0.82 (GPU ₹0.27, 69%) | ₹0.69 (GPU ₹0.14, 66%) | ₹0.64 (GPU ₹0.09, 59%) |
| RunPod Serverless L4 24GB (serverless) | ₹0.93 (GPU ₹0.38, 82%) | ₹0.75 (GPU ₹0.20, 76%) | ₹0.68 (GPU ₹0.13, 68%) |
| Vast.ai RTX 4090 24GB (median) | ₹0.79 (GPU ₹0.25, 67%) | ₹0.68 (GPU ₹0.13, 63%) | ₹0.64 (GPU ₹0.09, 58%) |

#### Platform volume needed to reach a fully loaded cost target (1.5-min calls)

| GPU offer | ≤ ₹2.00/min (mid) | ≤ ₹2.00/min (low) | ≤ ₹1.20/min (mid) | ≤ ₹1.20/min (low) |
|---|---|---|---|---|
| E2E Networks L4 24GB | 51,000 | 67,000 | 1,40,000 | 2,20,000 |
| E2E Networks L40S 48GB | 77,000 | 87,000 | 1,90,000 | 2,40,000 |
| E2E Networks H100 80GB (on-demand) | 2,20,000 | 2,20,000 | 4,60,000 | 7,20,000 |
| Yotta Shakti Cloud L40S 48GB (4-GPU cluster) | 4,50,000 | 7,70,000 | 36,90,000 | > 50,00,000 |
| GCP asia-south1 L4 24GB (g2-standard-4) (on-demand) | 69,000 | 88,000 | 1,80,000 | 3,60,000 |
| AWS ap-south-1 L4 24GB (g6.xlarge) (spot) | 48,000 | 60,000 | 1,20,000 | 1,80,000 |
| RunPod Serverless L4 24GB (serverless) | 46,000 | 48,000 | 1,20,000 | 1,70,000 |
| Vast.ai RTX 4090 24GB (median) | 50,000 | 59,000 | 1,30,000 | 1,70,000 |

#### Cost per outcome at 1,00,000 min/month, E2E L4, mid calls/GPU

| Outcome | Avg call | Success rate (est.) | Cost per call | Cost per outcome |
|---|---|---|---|---|
| Appointment booked (inbound) | 1.5 min | 60% | ₹2.08 | ₹3.47 |
| Payment promised (outbound reminder) | 1.5 min | 30% | ₹2.08 | ₹6.94 |
| Lead qualified (outbound) | 1.5 min | 10% | ₹2.08 | ₹20.82 |
| Appointment booked (inbound) | 4.0 min | 60% | ₹5.39 | ₹8.99 |
| Payment promised (outbound reminder) | 4.0 min | 30% | ₹5.39 | ₹17.98 |
| Lead qualified (outbound) | 4.0 min | 10% | ₹5.39 | ₹53.94 |

#### Draft price ladder and gross margin (E2E L4, Plivo)

| Plan | Price ₹/min (all-in) | Min. commitment/month | 1,00,000 min, mid calls/GPU, 1.5-min calls | 1,00,000 min, low calls/GPU, 1.5-min calls | 10,00,000 min, mid calls/GPU, 1.5-min calls | 10,00,000 min, low calls/GPU, 1.5-min calls |
|---|---|---|---|---|---|---|
| _Fully loaded cost ₹/min_ |  |  | ₹1.39 | ₹1.60 | ₹0.71 | ₹0.87 |
| Starter (pay as you go) | ₹3.00 | none | 52% | 45% | 74% | 69% |
| Growth | ₹2.60 | ₹25,000 | 45% | 36% | 71% | 65% |
| Scale | ₹2.25 | ₹1,50,000 | 36% | 27% | 66% | 60% |
| Enterprise (committed, 2+ lakh min) | ₹1.90 | ₹4,00,000 | 25% | 14% | 60% | 52% |

#### Competitor list prices

| Competitor | ₹/min | Note | Label | As of |
|---|---|---|---|---|
| Sarvam Voice Agents (PAYG) | ₹3.50 | +Rs 0.40/min if using Sarvam telephony | quoted | 2026-12-14 |
| Sarvam Voice Agents (Business) | ₹3.00 | Rs 1,99,999/month minimum | quoted | 2026-12-14 |
| Bolna AI (value) | ₹3.68 | standard tier Rs 5.52; enterprise 'as low as Rs 1.5/min' | quoted (via MIVA research thread, PR #3) | 2026-12-14 |
| Ringg AI | ₹6.00 | billed per second, telephony included | quoted (via MIVA research thread, PR #3) | 2026-12-14 |

<!-- END GENERATED TABLES -->

## Sources

All read on 2026-12-14 unless stated otherwise. E2E spot prices were added on 2026-12-14 from the same page.

- E2E Networks pricing (page generated 2026-12-10): https://www.e2enetworks.com/pricing
- Yotta Shakti Cloud pricing: https://shakticloud.ai/pricing.html
- GCP g2-standard-4 in asia-south1, third-party mirror updated 2026-01-15: https://calculator.holori.com/gcp/vm/g2-standard-4/asia-south1
- AWS g6.xlarge in ap-south-1, third-party mirror: https://www.doit.com/compute/spot/ap-south-1/g6.xlarge
- Azure NC4as T4 v3 (East US reference; India price not shown): https://instances.vantage.sh/azure/vm/nc4ast4-v3
- RunPod pricing: https://www.runpod.io/gpu-pricing
- Vast.ai marketplace prices, read 2026-11-16 by a third party: https://markaicode.com/pricing/vast-ai-pricing/
- Plivo Zentrunk India: https://www.plivo.com/sip-trunking/pricing/in/
- Sarvam Voice Agents pricing, including Vobiz telephony and number rental: https://docs.sarvam.ai/voice-agents/pricing
- Edesy, SIP trunk providers in India for AI calling (December 2026): https://edesy.in/blog/sip-trunk-providers-india-ai-calling-2026
- Exotel rates via CloudTalk (old third-party rate card, June 2026): https://www.cloudtalk.io/blog/exotel-pricing/
- Twilio Elastic SIP Trunking, India (October 2026): https://www.twilio.com/en-us/sip-trunking/pricing/in
- TRAI A2P termination charge and Bolna/Ringg prices: MIVA research thread, `research/REGULATORY_CHECKS.md` and `research/COMPETITOR_ANALYSIS.md` (PR #3)
- USD/INR, Bank of England series: https://www.poundsterlinglive.com/data/currencies/usd-pairs/USDINR-exchange-rate/history/2026
