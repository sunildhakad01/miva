# TRAI calling-rule checklist for a pilot (engineering view, needs legal confirmation)

Sources and dates are in `research/REGULATORY_CHECKS.md` (PR 3). Re-check before launch.

| # | Requirement | How MIVA handles it | Status |
|---|---|---|---|
| 1 | AI voice calls are application-to-person (A2P) commercial communication (TCCCPR amendment, Sep 2026) | Treat every outbound AI call as A2P; tenant declares CLI/headers in advance | Policy noted; carrier-side setup at P4 |
| 2 | Service/transactional calls from 1600-series (BFSI, govt) or 1601-series (phased; hospitals and labs with turnover >= ₹500 crore onboard by about 26 May 2027) | Tenant config must carry its assigned series/number; outbound refuses an unregistered sender (`sender_registered`) | Gate in code |
| 3 | Consent for the purpose of the call | `miva_telephony.outbound.check` refuses without consent for that purpose, or if revoked/expired | Done in code |
| 4 | DND scrubbing for promotional calls | Promotional calls need a fresh DND check; on-DND numbers refused | Done in code |
| 5 | Calling hours | Default window 10:00-19:00 IST per campaign, configurable; confirm the legal window | Default needs legal confirmation |
| 6 | Inbound calls to the clinic's own number | Not commercial communication from MIVA; AI disclosure still given | Done |
| 7 | Call records for complaints | Keep call metadata and consent evidence per tenant retention | Not started |

Appointment reminders for an existing booking are treated as **service** calls; marketing
(health camps, offers) is **promotional**. Legal must confirm this split for healthcare.
