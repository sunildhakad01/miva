# MIVA Competitor Analysis (India voice-agent pricing)

Status: **Phase P1.** Prices read from vendor pages on 2026-12-14 (web cache dates shown).
All prices exclude GST unless stated. Published list prices only; enterprise deals are lower
and not public.

## 1. Published rates

| Vendor | Agent rate (list) | What's included | Billing granularity | Telephony | Source (read 2026-12-14) |
|---|---|---|---|---|---|
| **Sarvam Voice Agents** | PAYG ₹3.50/min (<3,000 min/mo); Pro ₹3.25 (₹9,999 min. sub); Growth ₹3.15 (₹49,999); Business ₹3.00 (₹1,99,999); Enterprise custom from 2 lakh min/mo | STT, TTS, LLM included | **60-second pulse, rounded up** | Sarvam numbers (Vobiz) ₹0.20 per **30-s pulse**; BYO telephony free; forwarding ₹0.40 (PSTN) / ₹0.35 (SIP) per 30-s; number rental ₹59/30 days | https://docs.sarvam.ai/voice-agents/pricing.md |
| **Bolna AI** | "Value" stack ₹3.68/min (4¢); "Standard" ₹5.52/min (6¢); Pilots pack ₹3.83–4.25/min; **Enterprise "as low as ₹1.5/min"** | Depends on chosen STT/LLM/TTS tier | Not stated on page | Page is contradictory: "everything included" vs FAQ "telephony and platform fee added per minute" | https://www.bolna.ai/pricing |
| **Ringg AI** | ₹6 per connected minute | STT, TTS, LLM **and telephony** | **Per second** (prorated); failed calls free | Included, or BYO; phone numbers ₹499/mo; 2 concurrent calls included, +5 for ₹1,995 | https://www.ringg.ai/pricing.md |
| **Gnani.ai (Inya)** | Not published | — | — | — | Inc42 (Jul 2026) reports Gnani claims **>80% gross margin** from an in-house stack |
| Global platforms on India traffic (Retell, Bland, Vapi, ElevenLabs) | ₹10–18/min (secondary source, tier estimate) | varies, USD-priced | varies | varies | https://caller.digital/blog/voice-ai-vendor-pricing-teardown-india-2026 (Apr 2026, a competitor's blog) |
| CCaaS with AI add-on (Exotel, Ozonetel, Knowlarity) | ₹8–14/min (same secondary source) | telephony bundled | varies | bundled | same |
| Human call centre (benchmark) | ₹7–8/min excl. hiring/training (Inc42, unattributed) | — | — | — | https://inc42.com/features/the-unit-economics-of-indias-voice-ai-boom/ |

### Corrections to the master prompt's market table

- **Bolna** now publishes ₹3.68/min (value stack) and ₹5.52/min (standard), and an enterprise
  floor of ₹1.5/min. The prompt's "about $0.06/min (₹5.5)" matches only the standard tier.
  Inc42 (Jul 2026) also reports Bolna enterprise deals at ₹1.75–2/min.
- **Ringg's ₹6 includes telephony** and is billed per second. The prompt implied telephony
  might be extra.
- **Sarvam** figures in the prompt are correct; the important detail is the **60-second pulse**
  for agent minutes plus **30-second pulses** for telephony.

## 2. Effective price per call (worked example, list prices)

Billing granularity changes the real price a lot on short calls. Example: one call of
**1.5 minutes** (90 s) and one of **4 minutes**.

| Vendor / plan | 1.5-min call | Effective ₹/actual min | 4-min call | Effective ₹/actual min |
|---|---|---|---|---|
| Sarvam PAYG + Sarvam telephony | 2 × 3.50 + 3 × 0.20 = **₹7.60** | ₹5.07 | 4 × 3.50 + 8 × 0.20 = **₹15.60** | ₹3.90 |
| Sarvam Business + Sarvam telephony | 2 × 3.00 + 3 × 0.20 = **₹6.60** | ₹4.40 | 4 × 3.00 + 8 × 0.20 = **₹13.60** | ₹3.40 |
| Ringg (per second, telephony incl.) | 1.5 × 6 = **₹9.00** | ₹6.00 | **₹24.00** | ₹6.00 |
| Bolna value (granularity unknown, telephony excluded) | ≥ 1.5 × 3.68 = **≥ ₹5.52** + telephony | ≥ ₹3.68 | ≥ ₹14.72 + telephony | ≥ ₹3.68 |
| **MIVA target ₹2.50/min, per-second, telephony incl.** | **₹3.75** | ₹2.50 | **₹10.00** | ₹2.50 |

(Arithmetic only, from list prices above; not a quote from any vendor.)

## 3. What this means for MIVA

1. **The real price gap is larger than the headline gap on short calls.** Appointment calls
   are often short; per-second billing with telephony included is a concrete sales message
   against 60-second pulses.
2. **Enterprise floors are already ₹1.5–2/min** (Bolna). MIVA's ₹2–3 all-in is competitive on
   list price, but large tenants will push toward ₹1.5. That makes the ≤ ₹1.20 COGS target a
   hard floor, not a comfortable margin. Pass this to the cost model.
3. **Gnani's claimed >80% gross margin** shows an in-house, self-hosted stack is the winning
   structure in this market, which supports MIVA's self-hosted approach.
4. **Concurrency is priced** by some vendors (Ringg sells concurrency blocks). MIVA's plan-based
   concurrency caps are in line with the market.
5. **Simulation/testing is monetised** (Sarvam ₹2 per simulated run). MIVA's simulated-call
   feature can be priced, or given free as a differentiator.

## 4. Gaps and next checks

- Gnani, Smallest.ai (Atoms), Haptik, Exotel voicebot, Plivo and Vapi India pricing: not
  verified from vendor pages in this pass.
- Telephony carrier quotes (Exotel, Plivo, Vobiz, Tata Tele, Airtel IQ) are owned by the cost-model work.
- Feature comparison (languages, warm transfer, campaigns, DND checks, white-label) to be added
  after a hands-on trial of free tiers; no sign-ups were made in this pass (no spend, no accounts).
