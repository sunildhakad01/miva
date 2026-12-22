# Data Processing Agreement: draft outline (not legal advice)

> Draft written by an engineer from the DPDP Act, 2023 structure, to give counsel a starting
> point. **It must be reviewed by a lawyer before any customer sees it.** Verify the current
> DPDP Rules text (research/REGULATORY_CHECKS.md) before use.

Parties: the clinic or hospital (**Data Fiduciary**) and MediVault Technologies Pvt. Ltd.
operating MIVA (**Data Processor**).

1. **Subject matter.** MIVA answers and places phone calls for the Fiduciary to book, change and
   cancel appointments and answer enquiries.
2. **Personal data processed.** Caller phone number, patient name, relation to caller,
   appointment details, call audio in memory during the call, transcripts, call summaries.
   Recordings only if the Fiduciary enables them and callers are told.
3. **Instructions.** MIVA processes data only to run the Fiduciary's calls and as the Fiduciary
   instructs in writing.
4. **No other use.** No sale, no advertising, no model training on the Fiduciary's calls unless
   the Fiduciary opts in by contract and the data is de-identified.
5. **Location.** Data and inference stay in India (India-region deployment).
6. **Security.** TLS in transit, encryption at rest, per-tenant isolation, access control and
   audit logs, staff confidentiality.
7. **Retention.** Transcripts and summaries kept for [N] days (Fiduciary sets N), then deleted;
   recordings [M] days if enabled. Deletion on termination, with certificate.
8. **Data principal requests.** MIVA helps the Fiduciary answer access, correction and erasure
   requests within [X] days.
9. **Breach.** MIVA tells the Fiduciary without undue delay, and within [Y] hours, with the facts
   needed for the Fiduciary's notice to the Data Protection Board and affected people.
10. **Sub-processors.** Listed in an annex (cloud/GPU provider, telephony carrier, messaging
    provider); Fiduciary is told before changes.
11. **Audit.** Reasonable audit rights, or a recent independent assessment.
12. **Liability and term.** Commercial terms in the main agreement.

Annex A: sub-processors. Annex B: security measures. Annex C: retention schedule.
