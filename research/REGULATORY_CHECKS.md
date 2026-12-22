# MIVA Regulatory Checks (India): DPDP and TRAI

Status: **Phase P1, desk research, 2026-12-14. Not legal advice.** Every item tagged
**[verify]** was taken from a secondary source and must be checked against the Gazette or
TRAI original before we rely on it.

## 1. DPDP Act 2023 and DPDP Rules 2025

| Item | Finding | Source |
|---|---|---|
| Rules notified | 13–14 November 2025 (G.S.R. 843(E)) | PIB note (primary); dpdpactindia.com timeline |
| Phase 1 (immediate) | Definitions and Data Protection Board provisions | dpdpactindia.com **[verify]** |
| Phase 2 (~13 Nov 2026) | Consent Manager provisions. **Already in force as of this audit.** | dpdpactindia.com **[verify]** |
| Phase 3 (~13 May 2027) | Most Data Fiduciary duties: notice and consent, security safeguards, breach intimation, children's data, Data Principal rights, retention limits, cross-border rules | dpdpactindia.com **[verify]**; PIB confirms the 18-month phase-in |
| Consent | Separate, clear notice stating the specific purpose; withdrawable at any time; Consent Managers must be Indian companies | PIB note |
| Breach | Inform affected individuals without delay in plain language. Board reporting timeline (commonly reported as 72 h for the detailed report) | PIB (individuals); 72 h **[verify]** |
| Children | Verifiable parental consent, with exemptions incl. healthcare | PIB note |
| Penalties | Up to ₹250 cr (security safeguards), ₹200 cr (breach notification / children), ₹50 cr (others) | PIB note |

### Roles for MIVA

- **Tenant (clinic/hospital)** = Data Fiduciary for its patients. **MIVA** = Data Processor acting
  under contract. MIVA's own customer-account data (tenant staff, billing) = MIVA as Fiduciary.
- A **Data Processing Agreement** template is required per tenant before go-live.
- Health information is not a separate "sensitive" category under the DPDP Act, but a hospital
  tenant could be notified as a Significant Data Fiduciary; we should support audits, DPIAs and
  India-only storage (which the residency option already targets).

### Product requirements that follow

1. Per-tenant consent capture and evidence (who, when, purpose, channel) for outbound calls and recordings.
2. Recording off by default; announce recording at call start when on; per-tenant retention settings
   and automatic deletion.
3. Data Principal requests (access, correction, erasure) exposed via API to the tenant.
4. Breach runbook with timers for notifying tenants (who notify the Board and individuals).
5. India-region storage option for transcripts, recordings and logs; record any cross-border
   sub-processor (e.g. hosted LLM fallback) in the DPA.

## 2. TRAI: number series for service and transactional calls

| Series | Who | Status | Source |
|---|---|---|---|
| **140xx** | Promotional calls (telemarketers) | Existing; DND preferences apply | Dograh summary of TCCCPR **[verify]** |
| **1600xx** | Service/transactional calls by BFSI regulated entities and certain government bodies | RBI entities migrated in phases to 1 Mar 2026; SEBI and PFRDA entities by Feb–Mar 2026; **IRDAI entities by 15 Feb 2026** (TRAI Direction 16 Dec 2025) | TRAI PR 151/2025 (primary); Legal500 (RBI/SEBI/PFRDA dates) **[verify]** |
| **1601xx Phase I** | Utilities (electricity, water, gas, LPG) and logistics/courier | Direction 10 Aug 2026; onboarding within 90 days (by ~8 Nov 2026); 1601 numbers must never be used for promotion | TRAI Direction 10-08-2026 (primary) |
| **1601xx Phase II** | Retail chains, e-commerce, **hospitals, diagnostic laboratories**, telecom/ISPs, auto sales and service, travel, airlines, food and ride-hailing aggregators, lending service providers — **only if annual turnover ≥ ₹500 crore** in any of the last 3 FYs | Direction 27 Nov 2026; access providers must onboard within **180 days (by ~26 May 2027)** | TRAI PR 164/2026 (primary) |

### What this means for MIVA's healthcare vertical

- **Large hospital and diagnostic-lab tenants (≥ ₹500 cr turnover)** will need their service and
  transactional calls (appointment reminders, confirmations, reports ready) to originate from
  their own **1601 numbers** by mid-2027. MIVA must support **tenant-owned CLIs on tenant SIP
  trunks (bring-your-own telephony)**, and must not place those calls from a shared MIVA pool.
- Small clinics are not covered by Phase II today, but TRAI says it may add sectors later.
- Promotional calls (health camps, packages) must never go out on 1600/1601 numbers.

## 3. TRAI: TCCCPR Third Amendment (A2P calls) — directly covers AI voice agents

| Item | Finding | Source |
|---|---|---|
| Gazette date | 18 September 2026 | TRAI Regulation_18092026.pdf (primary) |
| A2P definition (new 2(ea)) | A voice call initiated by an application, software system or automated platform without direct human dialling, including autodialling, robocalls and **pre-recorded or artificial voice** calls | primary |
| Declaration (new reg. 4) | Every Sender must declare A2P use and the CLI ranges used, in advance, to the Originating Access Provider, recorded on DLT. **Undeclared A2P calls are treated as unsolicited commercial communication (UCC).** | primary |
| Commencement | Default 30 days (~18 Oct 2026); reg. 4 (declaration), 6, 8(a) and 18 at 60 days (**~17 Nov 2026, already in force**); Annexure items at 90 days (~17 Dec 2026) | primary |
| Termination charge | Up to ₹0.05/min on A2P calls, excluding 140/1600/1601 series, under the Fourth Amendment (4 Nov 2026), from a date TRAI notifies later | Dograh summary **[verify]** |
| Consent | Explicit consent verified directly or by registered means; consent-registration function with OTP; revocation; cooling-off before re-asking | AA Plus summary of the draft **[verify final text]** |
| Enforcement | Complaint thresholds plus AI-based "UCC_Detect" flags; first offence bars outgoing services for 15 days; repeat offence up to 1-year disconnection and blacklisting | Dograh summary **[verify]** |

### Product requirements that follow

1. **A2P declaration workflow**: each tenant (the Sender) declares its CLI ranges to its
   carrier/DLT before outbound campaigns are enabled. The console must block campaigns on
   undeclared CLIs.
2. **Consent ledger** per contact (source, timestamp, purpose, revocation), checked before every dial.
3. **DND/NCPR scrub** for any promotional campaign; service/transactional campaigns tagged and
   restricted to the correct series.
4. **Calling-window enforcement** in Asia/Kolkata and per-tenant quiet hours.
5. **Complaint-risk controls**: low retry caps, instant opt-out ("don't call me" → suppression list),
   and monitoring of answer/complaint rates per CLI so one tenant can't get a shared range blacklisted.
6. **Cost model**: add an A2P termination charge line (up to ₹0.05/min) once TRAI notifies the date.

## 4. AI disclosure

No Indian statute found in this pass that specifically mandates AI disclosure on voice calls.
MIVA's own rule 7 (identify as an AI assistant at the start, never claim to be human) already
exceeds this, and is also required by the Llama Acceptable Use Policy if any Llama-derived model
is used ("Representing that ... outputs are human-generated" is prohibited).

## 5. Open checks

- Read the DPDP Rules Gazette text for: Board breach-reporting timeline, log retention, Rule on
  cross-border transfer, and Phase dates.
- Read the final TCCCPR Third and Fourth Amendment texts for consent and termination-charge details.
- Check sector rules for healthcare calling (e.g. Telemedicine Practice Guidelines) for what an
  AI agent may and may not say about medical matters.
- Confirm whether DLT entity registration applies to the tenant, MIVA, or both, for A2P voice.

## Sources

- PIB, DPDP Rules 2025 note: https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf
- DPDP timeline: https://www.dpdpactindia.com/timeline.html
- TRAI PR 151/2025 (IRDAI 1600): https://trai.gov.in/sites/default/files/2025-12/PR_No.151of2025.pdf
- Legal500 on 1600 BFSI deadlines: https://www.legal500.com/intelligence/india/media-telecoms-it-entertainment/trais-1600-series-mandate-for-bfsi-regulatory-data-protection-and-customer-communication-risks
- TRAI Direction 10 Aug 2026 (1601 Phase I): https://www.trai.gov.in/sites/default/files/2026-08/Direction_10082026.pdf
- TRAI PR 164/2026 (1601 Phase II): https://www.trai.gov.in/sites/default/files/2026-11/PR_No164of2026.pdf
- TCCCPR Third Amendment: https://www.trai.gov.in/sites/default/files/2026-09/Regulation_18092026.pdf
- Dograh summary of TRAI AI-call rules: https://www.dograh.com/hub/blogs/trai-rules-ai-calls
- AA Plus on the draft amendment: https://www.aaplusconsultants.com/article-tcccpr-third-amendment.html
