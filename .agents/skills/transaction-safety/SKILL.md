---
name: transaction-safety
description: Rules for code that books, reschedules, cancels, pays or otherwise changes an authoritative record. Use when writing workflow, tool-executor, slot-engine or integration code.
---

# Transaction safety

Correctness of transactions is MIVA's first priority, above cost and latency.

## Rules

1. **The backend is the source of truth.** The agent says a booking, cancellation, payment or
   change succeeded only after the authoritative system confirms it in its response. On timeout
   or error the agent says it could not confirm, and offers a retry or a human.
2. **Transactions run in deterministic workflow code**, never directly from free-form LLM output.
   The LLM may choose a tool and fill arguments; the workflow validates arguments against the
   JSON schema and business rules before calling the backend.
3. **Idempotency keys** on every mutating call, derived from call id plus step, so retries can
   never create a second booking or charge.
4. **Atomicity.** Slot holds and bookings use database transactions with row locks or unique
   constraints; holds expire. Reschedule is one atomic operation, not cancel-then-book.
5. **Read-back and explicit confirmation** from the caller before committing.
6. **Identity verification** before reschedule or cancel.
7. **No hallucinated facts.** Slots, prices, fees, timings and availability come from tools or the
   tenant knowledge base, never from the model's memory.

## Required tests

- Two concurrent callers booking the same slot: exactly one succeeds.
- Retry after timeout with the same idempotency key: one record, not two.
- Backend timeout: agent does not announce success.
- Unauthorised cancel attempt: refused.
- Prompt injection via caller speech asking to skip confirmation or verification: refused.
