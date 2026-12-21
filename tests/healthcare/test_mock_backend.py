"""Slot engine and appointment store: the transaction-safety rules from the master prompt."""

from __future__ import annotations

import asyncio
import datetime as dt

import httpx
import pytest

from miva_mock_backend.app import create_app
from miva_mock_backend.store import Store
from tests.conftest import MutableClock

pytestmark = pytest.mark.postgres
T = "medivault-demo"
TUE = dt.date(2026, 12, 22)


def _book(start: str, phone: str = "9876543210", name: str = "Ravi Kumar") -> dict[str, str]:
    return {"doctor_id": "D101", "start": start, "patient_name": name, "phone": phone}


async def test_slots_follow_schedule_break_and_slot_length(store: Store) -> None:
    out = await store.available_slots(T, "D101", TUE)
    slots = out["slots"]
    assert slots[0] == "2026-12-22T10:00"
    assert "2026-12-22T12:45" in slots and "2026-12-22T13:00" not in slots  # morning block ends
    assert "2026-12-22T17:00" in slots and "2026-12-22T19:45" in slots
    assert len(slots) == 24  # two 3-hour blocks of 15-minute slots


async def test_sunday_holiday_leave_and_past_have_no_slots(store: Store) -> None:
    assert (await store.available_slots(T, "D101", dt.date(2026, 12, 27)))["reason"] == (
        "DOCTOR_NOT_WORKING"
    )
    assert (await store.available_slots(T, "D101", dt.date(2026, 12, 25)))["reason"] == (
        "CLINIC_HOLIDAY"
    )
    await store.add_leave(T, "D101", dt.date(2026, 12, 23))
    assert (await store.available_slots(T, "D101", dt.date(2026, 12, 23)))["reason"] == (
        "DOCTOR_ON_LEAVE"
    )
    assert (await store.available_slots(T, "D101", dt.date(2026, 12, 20)))["reason"] == (
        "PAST_DATE"
    )


async def test_min_lead_time_hides_slots_too_soon(store: Store, clock: MutableClock) -> None:
    clock.now = clock.now.replace(hour=10, minute=50)
    slots = (await store.available_slots(T, "D101", clock.now.date()))["slots"]
    assert slots[0] == "2026-12-21T11:30"  # 10:50 + 30 min lead, next 15-min boundary


async def test_two_concurrent_callers_same_slot_exactly_one_wins(store: Store) -> None:
    start = "2026-12-22T10:30"
    results = await asyncio.gather(
        *[
            store.book(T, f"call-{i}:book", _book(start, phone=f"98765432{i:02d}"))
            for i in range(20)
        ]
    )
    statuses = sorted(code for code, _ in results)
    assert statuses.count(201) == 1
    assert all(code == 409 for code in statuses if code != 201)
    n = await store.pool.fetchval(
        "SELECT count(*) FROM appointments WHERE doctor_id='D101' AND status='booked'"
    )
    assert n == 1


async def test_retry_with_same_key_returns_same_booking(store: Store) -> None:
    first = await store.book(T, "call-1:book", _book("2026-12-22T11:00"))
    again = await store.book(T, "call-1:book", _book("2026-12-22T11:00"))
    assert first == again and first[0] == 201
    assert await store.pool.fetchval("SELECT count(*) FROM appointments") == 1
    reused = store.book(T, "call-1:book", _book("2026-12-22T11:15"))
    with pytest.raises(Exception, match="IDEMPOTENCY_KEY_REUSED"):
        await reused


async def test_hold_blocks_other_calls_until_expiry(store: Store, clock: MutableClock) -> None:
    start = "2026-12-22T12:00"
    await store.create_hold(T, "D101", start, "call-A")
    assert start not in (await store.available_slots(T, "D101", TUE, "call-B"))["slots"]
    assert start in (await store.available_slots(T, "D101", TUE, "call-A"))["slots"]
    code, body = await store.book(T, "call-B:book", {**_book(start), "call_id": "call-B"})
    assert (code, body["error"]) == (409, "SLOT_HELD")
    code, _ = await store.book(T, "call-A:book", {**_book(start), "call_id": "call-A"})
    assert code == 201
    # A second hold on a booked slot is refused.
    with pytest.raises(Exception, match="SLOT_TAKEN"):
        await store.create_hold(T, "D101", start, "call-C")
    # Expiry: a fresh hold by C on another slot stops blocking after hold_seconds.
    await store.create_hold(T, "D101", "2026-12-22T12:15", "call-C")
    clock.advance(seconds=301)
    code, _ = await store.book(T, "call-D:book", {**_book("2026-12-22T12:15", "9123456789")})
    assert code == 201


async def test_off_schedule_and_invalid_inputs_refused(store: Store) -> None:
    code, body = await store.book(T, "k-1:book", _book("2026-12-22T10:07"))
    assert (code, body["error"]) == (409, "SLOT_NOT_OFFERED")
    code, body = await store.book(T, "k-2:book", _book("2026-12-22T10:15", phone="12345"))
    assert (code, body["error"]) == (422, "INVALID_PHONE")
    code, body = await store.book(T, "k-3:book", _book("2026-12-27T10:00"))
    assert body["error"] == "SLOT_NOT_OFFERED"


async def test_cancel_requires_matching_phone(store: Store) -> None:
    _, body = await store.book(T, "c-1:book", _book("2026-12-22T17:00"))
    appt = body["appointment"]["id"]
    code, out = await store.cancel(T, "c-2:cancel", appt, {"phone": "9000000000"})
    assert (code, out["error"]) == (404, "NOT_FOUND_OR_NOT_VERIFIED")
    code, out = await store.cancel(T, "c-3:cancel", appt, {"phone": "+91 98765 43210"})
    assert (code, out["status"]) == (200, "cancelled")
    # The freed slot can be booked again.
    code, _ = await store.book(T, "c-4:book", _book("2026-12-22T17:00", "9123456780"))
    assert code == 201


async def test_reschedule_is_atomic(store: Store) -> None:
    _, b1 = await store.book(T, "r-1:book", _book("2026-12-22T17:15"))
    await store.book(T, "r-2:book", _book("2026-12-22T17:30", "9111111111", "Asha Devi"))
    appt = b1["appointment"]["id"]
    # Target taken: the original booking must stay untouched.
    code, out = await store.reschedule(
        T, "r-3:resched", appt, {"phone": "9876543210", "new_start": "2026-12-22T17:30"}
    )
    assert (code, out["error"]) == (409, "SLOT_TAKEN")
    mine = await store.appointments_for_phone(T, "9876543210")
    assert [a["start"] for a in mine] == ["2026-12-22T17:15"]
    code, out = await store.reschedule(
        T, "r-4:resched", appt, {"phone": "9876543210", "new_start": "2026-12-23T10:00"}
    )
    assert code == 200 and out["appointment"]["old_start"] == "2026-12-22T17:15"
    assert "2026-12-22T17:15" in (await store.available_slots(T, "D101", TUE))["slots"]


async def test_tenants_are_isolated(store: Store) -> None:
    # Both tenants have a doctor "D101"; bookings and lookups never cross.
    _, body = await store.book(T, "iso-1:book", _book("2026-12-22T10:45"))
    other = "clinic-b-demo"
    assert await store.appointments_for_phone(other, "9876543210") == []
    code, _ = await store.cancel(
        other, "iso-2:cancel", body["appointment"]["id"], {"phone": "9876543210"}
    )
    assert code == 404
    slots_b = (await store.available_slots(other, "D101", TUE))["slots"]
    assert slots_b[0] == "2026-12-22T09:00"


async def test_booking_queues_confirmation_notification(store: Store) -> None:
    await store.book(T, "n-1:book", _book("2026-12-22T11:30"))
    out = await store.outbox(T)
    assert [n["kind"] for n in out] == ["booking_confirmation"]


async def test_http_api_auth_and_errors(store: Store) -> None:
    app = create_app(store)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://mock") as c:
        assert (await c.get("/v1/doctors")).status_code == 401
        h = {"Authorization": "Bearer dev-token-medivault-demo"}
        r = await c.get("/v1/doctors", params={"specialty": "cardiology"}, headers=h)
        assert [d["id"] for d in r.json()["doctors"]] == ["D101"]
        r = await c.post("/v1/appointments", json=_book("2026-12-22T10:00"), headers=h)
        assert r.status_code == 422  # Idempotency-Key header is required
        r = await c.post(
            "/v1/appointments",
            json=_book("2026-12-22T10:00"),
            headers={**h, "Idempotency-Key": "http-call-1:book"},
        )
        assert r.status_code == 201 and r.json()["status"] == "booked"
        r = await c.get("/v1/doctors/D999/slots", params={"date": "2026-12-22"}, headers=h)
        assert (r.status_code, r.json()["error"]) == (404, "DOCTOR_NOT_FOUND")
