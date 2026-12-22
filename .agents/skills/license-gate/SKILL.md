---
name: license-gate
description: Pass/fail licence check for commercial SaaS resale. Use before adding any model, weights, dataset, library, container image or third-party service to MIVA.
---

# Licence gate

MIVA is a hosted SaaS resold to third parties. A component that fails this gate is ineligible
regardless of quality.

## Procedure

1. Find the **actual licence text**: the LICENSE file in the source repository at the exact
   version or commit you will use, plus any separate weights licence, acceptable-use policy or
   dataset terms. Model-card summaries and badges are not enough.
2. Answer each question with a quote and a link:
   - Is commercial use allowed?
   - Is offering it as part of a hosted service to third parties allowed? (Watch SSPL, RSAL,
     BSL, Commons Clause, "no SaaS" or "no competing service" clauses.)
   - Is resale or sublicensing of outputs restricted?
   - Are there field-of-use or acceptable-use restrictions that cover our use (healthcare,
     telecom, collections)?
   - Are there user-count, revenue or MAU thresholds?
   - Attribution or notice duties?
   - Copyleft that would reach our code if we modify or network-serve it (AGPL)?
   - For weights: what licence covers the **training data**, and does it carry NC, research-only
     or share-alike terms that the weights inherit by their own terms?
3. Record the result in `research/LICENSE_AUDIT.md`: component, version, licence, link to the
   licence text, verdict (PASS, FAIL, NEEDS LEGAL REVIEW), the quotes behind it, date checked.
4. On PASS, add the component to `THIRD_PARTY_NOTICES.md` with its attribution duties.
5. On NEEDS LEGAL REVIEW, do not ship it; note it as a blocker in `docs/PROJECT_STATE.md`.

## Common traps

- CC BY-NC, CC BY-NC-SA and "research only" datasets or weights: FAIL.
- Licences that changed between versions (for example Redis after 7.2): check the version you pin.
- "Open" models with custom licences: read the whole licence and the acceptable-use policy.
- Gated downloads: clicking "agree" binds the organisation; record what was agreed.
