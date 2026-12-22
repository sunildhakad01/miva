# Appointment API contract (mock backend)

This is the contract MIVA's agent uses for appointments. The **mock** in
`miva_mock_backend` implements it on PostgreSQL with synthetic data. It is **not** connected to
MediVault. When MediVault API access exists (blocker B3), `integrations/medivault` gets an adapter
that maps MediVault's real API onto this contract; the agent does not change.

All times are India Standard Time, written `YYYY-MM-DDTHH:MM`. Every request carries
`Authorization: Bearer <tenant token>`; the token decides the tenant, and no request can read or
change another tenant's data.

| Method | Path | Purpose |
|---|---|---|
| GET | `/v1/healthz` | Liveness |
| GET | `/v1/clinics` | Name, address, phone, timings |
| GET | `/v1/doctors?specialty=&name=` | Directory: id, name, Hindi name, specialty, fee, slot length |
| GET | `/v1/doctors/{id}/slots?date=YYYY-MM-DD&call_id=` | Free slots; `reason` when empty (`CLINIC_HOLIDAY`, `DOCTOR_ON_LEAVE`, `DOCTOR_NOT_WORKING`, `FULLY_BOOKED`, `NO_MORE_SLOTS_TODAY`, `PAST_DATE`, `BEYOND_BOOKING_HORIZON`) |
| POST | `/v1/holds` | Hold a slot for one call (default 300 s). One hold per call |
| DELETE | `/v1/holds/{id}` | Release a hold |
| POST | `/v1/appointments` | Book. **Requires `Idempotency-Key`** |
| POST | `/v1/appointments/lookup` | Upcoming appointments for a phone number |
| POST | `/v1/appointments/{id}/cancel` | Cancel; body has the booking's phone. **Requires `Idempotency-Key`** |
| POST | `/v1/appointments/{id}/reschedule` | Atomic move; body has phone and `new_start`. **Requires `Idempotency-Key`** |
| POST | `/v1/waitlist` | Add to a date's waiting list |
| POST | `/v1/admin/leaves` | Mark a doctor on leave (test/admin) |
| GET | `/v1/admin/outbox` | Queued WhatsApp/SMS confirmations (the mock never sends) |

## Guarantees the agent relies on

1. **No double booking.** Per-slot advisory lock in each transaction, plus a partial unique index
   on active appointments. Tested with 20 concurrent bookings of one slot: exactly one succeeds.
2. **Idempotency.** A repeated key with the same body returns the first response (same booking
   id). The same key with a different body returns `409 IDEMPOTENCY_KEY_REUSED`.
3. **Holds.** A slot held by another call is not offered and cannot be booked until the hold
   expires.
4. **Reschedule is atomic.** If the new slot is taken, the original appointment is untouched.
5. **Identity.** Cancel and reschedule need the phone on the booking. Unknown id and wrong phone
   give the same `404 NOT_FOUND_OR_NOT_VERIFIED`, so ids cannot be probed. The agent also checks
   the patient's name before it calls these endpoints.
6. **Errors** are JSON `{"error": CODE, ...}`: `SLOT_TAKEN`, `SLOT_HELD`, `SLOT_NOT_OFFERED`,
   `INVALID_PHONE`, `INVALID_START`, `DOCTOR_NOT_FOUND`, `ALREADY_CANCELLED`, `SAME_SLOT`.
   A 5xx or timeout means the outcome is unknown; the agent then says it could not confirm and
   retries with the same idempotency key.

Interactive schema: run the mock and open `/docs`.
