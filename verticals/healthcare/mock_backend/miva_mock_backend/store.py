"""Slot engine and appointment store on PostgreSQL (asyncpg).

Rules enforced here, not in the agent:
- a slot exists only inside the doctor's schedule, outside leave and clinic holidays, and at least
  ``min_lead`` in the future;
- one active appointment per doctor per start time (advisory lock + partial unique index);
- a hold blocks a slot for other calls until it expires;
- reschedule is one transaction (the old slot is freed only if the new one is booked);
- cancel and reschedule need the phone number on the booking (identity check);
- mutating calls take an idempotency key, and a replay returns the first response.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import secrets
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from importlib import resources
from typing import Any
from zoneinfo import ZoneInfo

import asyncpg

from miva_mock_backend import seed

IST = ZoneInfo("Asia/Kolkata")
Clock = Callable[[], dt.datetime]


def system_clock() -> dt.datetime:
    return dt.datetime.now(tz=IST)


class BackendError(Exception):
    """An error with a stable machine-readable code and an HTTP status."""

    def __init__(self, code: str, status: int, detail: dict[str, Any] | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.status = status
        self.detail = detail or {}


@dataclass(frozen=True)
class StoreConfig:
    hold_seconds: int = 300
    min_lead: dt.timedelta = dt.timedelta(minutes=30)
    booking_horizon_days: int = 60


def _local(ts: dt.datetime) -> dt.datetime:
    return ts.astimezone(IST)


def fmt_start(ts: dt.datetime) -> str:
    """Local IST start time as ``YYYY-MM-DDTHH:MM``."""
    return _local(ts).strftime("%Y-%m-%dT%H:%M")


def parse_start(raw: str) -> dt.datetime:
    try:
        naive = dt.datetime.strptime(raw, "%Y-%m-%dT%H:%M")
    except ValueError as exc:
        raise BackendError("INVALID_START", 422, {"expected": "YYYY-MM-DDTHH:MM (IST)"}) from exc
    return naive.replace(tzinfo=IST)


def normalise_phone(raw: str) -> str:
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) != 10 or digits[0] not in "6789":
        raise BackendError("INVALID_PHONE", 422, {"expected": "10-digit Indian mobile number"})
    return digits


def _new_id(prefix: str) -> str:
    # Short, speakable, unguessable enough for a mock: e.g. "A7K3QX".
    alphabet = "ACDEFHJKMNPQRTUVWXY3479"
    return prefix + "".join(secrets.choice(alphabet) for _ in range(5))


def _request_hash(payload: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _slot_lock_key(tenant_id: str, doctor_id: str, start: dt.datetime) -> int:
    digest = hashlib.sha256(f"{tenant_id}|{doctor_id}|{start.isoformat()}".encode()).digest()
    return int.from_bytes(digest[:8], "big", signed=True)


class Store:
    def __init__(
        self, pool: asyncpg.Pool, clock: Clock = system_clock, config: StoreConfig | None = None
    ) -> None:
        self.pool = pool
        self.clock = clock
        self.config = config or StoreConfig()

    # ----- setup -------------------------------------------------------------------------

    async def create_schema(self) -> None:
        sql = resources.files("miva_mock_backend").joinpath("schema.sql").read_text("utf-8")
        async with self.pool.acquire() as con:
            await con.execute(sql)

    async def seed(self, tokens: dict[str, str] | None = None) -> None:
        tokens = tokens or seed.DEV_TOKENS
        async with self.pool.acquire() as con, con.transaction():
            for t in seed.TENANTS:
                await con.execute(
                    "INSERT INTO tenants (id, name, api_token) VALUES ($1, $2, $3) "
                    "ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name, "
                    "api_token = EXCLUDED.api_token",
                    t["id"],
                    t["name"],
                    tokens[t["id"]],
                )
            for c in seed.CLINICS:
                await con.execute(
                    "INSERT INTO clinics VALUES ($1,$2,$3,$4,$5,$6) ON CONFLICT DO NOTHING",
                    c["tenant_id"],
                    c["id"],
                    c["name"],
                    c["address"],
                    c["phone"],
                    c["timings"],
                )
            for d in seed.DOCTORS:
                await con.execute(
                    "INSERT INTO doctors VALUES ($1,$2,$3,$4,$5,$6,$7,$8) ON CONFLICT DO NOTHING",
                    d["tenant_id"],
                    d["id"],
                    d["clinic_id"],
                    d["name"],
                    d["name_hi"],
                    d["specialty"],
                    d["fee_inr"],
                    d["slot_minutes"],
                )
            await con.execute("DELETE FROM doctor_schedules")
            for s in seed.schedules():
                await con.execute(
                    "INSERT INTO doctor_schedules VALUES ($1,$2,$3,$4,$5)",
                    s["tenant_id"],
                    s["doctor_id"],
                    s["weekday"],
                    dt.time.fromisoformat(s["start_time"]),
                    dt.time.fromisoformat(s["end_time"]),
                )
            for h in seed.HOLIDAYS:
                await con.execute(
                    "INSERT INTO clinic_holidays VALUES ($1,$2,$3,$4) ON CONFLICT DO NOTHING",
                    h["tenant_id"],
                    h["clinic_id"],
                    dt.date.fromisoformat(h["holiday_date"]),
                    h["name"],
                )

    async def tenant_for_token(self, token: str) -> str | None:
        row = await self.pool.fetchrow("SELECT id FROM tenants WHERE api_token = $1", token)
        return None if row is None else str(row["id"])

    # ----- reads -------------------------------------------------------------------------

    async def clinics(self, tenant_id: str) -> list[dict[str, Any]]:
        rows = await self.pool.fetch(
            "SELECT id, name, address, phone, timings FROM clinics WHERE tenant_id=$1 ORDER BY id",
            tenant_id,
        )
        return [dict(r) for r in rows]

    async def doctors(
        self, tenant_id: str, specialty: str | None = None, name: str | None = None
    ) -> list[dict[str, Any]]:
        rows = await self.pool.fetch(
            "SELECT id, clinic_id, name, name_hi, specialty, fee_inr, slot_minutes FROM doctors "
            "WHERE tenant_id=$1 "
            "AND ($2::text IS NULL OR specialty = $2) "
            "AND ($3::text IS NULL OR lower(name) LIKE '%' || lower($3) || '%') ORDER BY id",
            tenant_id,
            specialty,
            name,
        )
        return [dict(r) for r in rows]

    async def _doctor(
        self, con: asyncpg.Connection, tenant_id: str, doctor_id: str
    ) -> asyncpg.Record:
        row = await con.fetchrow(
            "SELECT * FROM doctors WHERE tenant_id=$1 AND id=$2", tenant_id, doctor_id
        )
        if row is None:
            raise BackendError("DOCTOR_NOT_FOUND", 404)
        return row

    async def _schedule_starts(
        self, con: asyncpg.Connection, tenant_id: str, doctor: asyncpg.Record, day: dt.date
    ) -> list[dt.datetime]:
        """All schedule slot starts on ``day``, ignoring bookings and holds."""
        now = self.clock()
        if day < now.astimezone(IST).date() or day > (
            now.astimezone(IST).date() + dt.timedelta(days=self.config.booking_horizon_days)
        ):
            return []
        off = await con.fetchval(
            "SELECT EXISTS (SELECT 1 FROM doctor_leaves WHERE tenant_id=$1 AND doctor_id=$2 "
            "AND leave_date=$3) OR EXISTS (SELECT 1 FROM clinic_holidays WHERE tenant_id=$1 "
            "AND clinic_id=$4 AND holiday_date=$3)",
            tenant_id,
            doctor["id"],
            day,
            doctor["clinic_id"],
        )
        if off:
            return []
        blocks = await con.fetch(
            "SELECT start_time, end_time FROM doctor_schedules WHERE tenant_id=$1 "
            "AND doctor_id=$2 AND weekday=$3 ORDER BY start_time",
            tenant_id,
            doctor["id"],
            day.weekday(),
        )
        step = dt.timedelta(minutes=int(doctor["slot_minutes"]))
        earliest = now + self.config.min_lead
        starts: list[dt.datetime] = []
        for b in blocks:
            t = dt.datetime.combine(day, b["start_time"], tzinfo=IST)
            end = dt.datetime.combine(day, b["end_time"], tzinfo=IST)
            while t + step <= end:
                if t >= earliest:
                    starts.append(t)
                t += step
        return starts

    async def available_slots(
        self, tenant_id: str, doctor_id: str, day: dt.date, call_id: str | None = None
    ) -> dict[str, Any]:
        async with self.pool.acquire() as con:
            doctor = await self._doctor(con, tenant_id, doctor_id)
            starts = await self._schedule_starts(con, tenant_id, doctor, day)
            if not starts:
                reason = await self._closed_reason(con, tenant_id, doctor, day)
                return {
                    "doctor_id": doctor_id,
                    "date": day.isoformat(),
                    "slots": [],
                    "reason": reason,
                }
            taken = await con.fetch(
                "SELECT start_at FROM appointments WHERE tenant_id=$1 AND doctor_id=$2 "
                "AND status='booked' AND start_at = ANY($3::timestamptz[]) "
                "UNION SELECT start_at FROM slot_holds WHERE tenant_id=$1 AND doctor_id=$2 "
                "AND start_at = ANY($3::timestamptz[]) AND expires_at > $4 "
                "AND ($5::text IS NULL OR call_id <> $5)",
                tenant_id,
                doctor_id,
                starts,
                self.clock(),
                call_id,
            )
        busy = {r["start_at"] for r in taken}
        free = [fmt_start(s) for s in starts if s not in busy]
        return {
            "doctor_id": doctor_id,
            "date": day.isoformat(),
            "slots": free,
            "reason": None if free else "FULLY_BOOKED",
        }

    async def _closed_reason(
        self, con: asyncpg.Connection, tenant_id: str, doctor: asyncpg.Record, day: dt.date
    ) -> str:
        today = self.clock().astimezone(IST).date()
        if day < today:
            return "PAST_DATE"
        if day > today + dt.timedelta(days=self.config.booking_horizon_days):
            return "BEYOND_BOOKING_HORIZON"
        if await con.fetchval(
            "SELECT 1 FROM clinic_holidays WHERE tenant_id=$1 AND clinic_id=$2 AND holiday_date=$3",
            tenant_id,
            doctor["clinic_id"],
            day,
        ):
            return "CLINIC_HOLIDAY"
        if await con.fetchval(
            "SELECT 1 FROM doctor_leaves WHERE tenant_id=$1 AND doctor_id=$2 AND leave_date=$3",
            tenant_id,
            doctor["id"],
            day,
        ):
            return "DOCTOR_ON_LEAVE"
        has_blocks = await con.fetchval(
            "SELECT 1 FROM doctor_schedules WHERE tenant_id=$1 AND doctor_id=$2 AND weekday=$3",
            tenant_id,
            doctor["id"],
            day.weekday(),
        )
        return "NO_MORE_SLOTS_TODAY" if has_blocks else "DOCTOR_NOT_WORKING"

    async def appointments_for_phone(self, tenant_id: str, phone: str) -> list[dict[str, Any]]:
        digits = normalise_phone(phone)
        rows = await self.pool.fetch(
            "SELECT a.id, a.doctor_id, d.name AS doctor_name, d.name_hi AS doctor_name_hi, "
            "a.start_at, a.patient_name, a.booked_for, a.status FROM appointments a "
            "JOIN doctors d ON d.tenant_id=a.tenant_id AND d.id=a.doctor_id "
            "WHERE a.tenant_id=$1 AND a.phone=$2 AND a.status='booked' AND a.start_at >= $3 "
            "ORDER BY a.start_at",
            tenant_id,
            digits,
            self.clock(),
        )
        return [self._appointment_out(r) for r in rows]

    @staticmethod
    def _appointment_out(r: asyncpg.Record) -> dict[str, Any]:
        out = {k: r[k] for k in r.keys() if k not in ("start_at", "phone", "tenant_id")}  # noqa: SIM118
        out["start"] = fmt_start(r["start_at"])
        for k in ("created_at", "updated_at"):
            out.pop(k, None)
        return out

    # ----- writes ------------------------------------------------------------------------

    async def _idempotent(
        self,
        tenant_id: str,
        key: str,
        request: dict[str, Any],
        action: Callable[[asyncpg.Connection], Awaitable[tuple[int, dict[str, Any]]]],
    ) -> tuple[int, dict[str, Any]]:
        if not key or len(key) > 200:
            raise BackendError("IDEMPOTENCY_KEY_REQUIRED", 400)
        req_hash = _request_hash(request)
        async with self.pool.acquire() as con, con.transaction():
            await con.execute(
                "SELECT pg_advisory_xact_lock(hashtext($1 || '|' || $2))", tenant_id, key
            )
            prior = await con.fetchrow(
                "SELECT request_hash, status_code, response FROM idempotency_keys "
                "WHERE tenant_id=$1 AND key=$2",
                tenant_id,
                key,
            )
            if prior is not None:
                if prior["request_hash"] != req_hash:
                    raise BackendError("IDEMPOTENCY_KEY_REUSED", 409)
                return int(prior["status_code"]), dict(json.loads(prior["response"]))
            try:
                async with con.transaction():  # savepoint: errors are stored, not half-applied
                    status, body = await action(con)
            except BackendError as err:
                status, body = err.status, {"error": err.code, **err.detail}
            await con.execute(
                "INSERT INTO idempotency_keys (tenant_id, key, request_hash, status_code, "
                "response) VALUES ($1,$2,$3,$4,$5::jsonb)",
                tenant_id,
                key,
                req_hash,
                status,
                json.dumps(body),
            )
            return status, body

    async def _lock_slot(
        self, con: asyncpg.Connection, tenant_id: str, doctor_id: str, start: dt.datetime
    ) -> None:
        await con.execute(
            "SELECT pg_advisory_xact_lock($1)", _slot_lock_key(tenant_id, doctor_id, start)
        )

    async def _check_slot_free(
        self,
        con: asyncpg.Connection,
        tenant_id: str,
        doctor_id: str,
        start: dt.datetime,
        call_id: str | None,
        hold_id: str | None = None,
    ) -> None:
        doctor = await self._doctor(con, tenant_id, doctor_id)
        if start not in await self._schedule_starts(con, tenant_id, doctor, start.date()):
            raise BackendError("SLOT_NOT_OFFERED", 409)
        booked = await con.fetchval(
            "SELECT 1 FROM appointments WHERE tenant_id=$1 AND doctor_id=$2 AND start_at=$3 "
            "AND status='booked'",
            tenant_id,
            doctor_id,
            start,
        )
        if booked:
            raise BackendError("SLOT_TAKEN", 409)
        holder = await con.fetchrow(
            "SELECT id, call_id FROM slot_holds WHERE tenant_id=$1 AND doctor_id=$2 "
            "AND start_at=$3 AND expires_at > $4",
            tenant_id,
            doctor_id,
            start,
            self.clock(),
        )
        if holder is not None and holder["call_id"] != call_id and holder["id"] != hold_id:
            raise BackendError("SLOT_HELD", 409)

    async def create_hold(
        self, tenant_id: str, doctor_id: str, start_raw: str, call_id: str
    ) -> dict[str, Any]:
        start = parse_start(start_raw)
        async with self.pool.acquire() as con, con.transaction():
            await self._lock_slot(con, tenant_id, doctor_id, start)
            await self._check_slot_free(con, tenant_id, doctor_id, start, call_id)
            # One hold per call: release any earlier hold this call had.
            await con.execute(
                "DELETE FROM slot_holds WHERE tenant_id=$1 AND (call_id=$2 OR "
                "(doctor_id=$3 AND start_at=$4))",
                tenant_id,
                call_id,
                doctor_id,
                start,
            )
            hold_id = _new_id("H")
            expires = self.clock() + dt.timedelta(seconds=self.config.hold_seconds)
            await con.execute(
                "INSERT INTO slot_holds VALUES ($1,$2,$3,$4,$5,$6)",
                tenant_id,
                hold_id,
                doctor_id,
                start,
                call_id,
                expires,
            )
        return {
            "hold_id": hold_id,
            "doctor_id": doctor_id,
            "start": fmt_start(start),
            "expires_at": expires.isoformat(),
        }

    async def release_hold(self, tenant_id: str, hold_id: str) -> None:
        await self.pool.execute(
            "DELETE FROM slot_holds WHERE tenant_id=$1 AND id=$2", tenant_id, hold_id
        )

    async def book(
        self, tenant_id: str, key: str, req: dict[str, Any]
    ) -> tuple[int, dict[str, Any]]:
        async def action(con: asyncpg.Connection) -> tuple[int, dict[str, Any]]:
            doctor_id = str(req.get("doctor_id") or "")
            start = parse_start(str(req.get("start") or ""))
            name = str(req.get("patient_name") or "").strip()
            if not (2 <= len(name) <= 80):
                raise BackendError("INVALID_PATIENT_NAME", 422)
            phone = normalise_phone(str(req.get("phone") or ""))
            booked_for = str(req.get("booked_for") or "self")[:40]
            call_id = req.get("call_id")
            await self._lock_slot(con, tenant_id, doctor_id, start)
            await self._check_slot_free(
                con,
                tenant_id,
                doctor_id,
                start,
                str(call_id) if call_id else None,
                str(req.get("hold_id") or "") or None,
            )
            appt_id = _new_id("A")
            await con.execute(
                "INSERT INTO appointments (tenant_id, id, doctor_id, start_at, patient_name, "
                "phone, booked_for, status) VALUES ($1,$2,$3,$4,$5,$6,$7,'booked')",
                tenant_id,
                appt_id,
                doctor_id,
                start,
                name,
                phone,
                booked_for,
            )
            await con.execute(
                "DELETE FROM slot_holds WHERE tenant_id=$1 AND doctor_id=$2 AND start_at=$3",
                tenant_id,
                doctor_id,
                start,
            )
            await self._notify(
                con,
                tenant_id,
                appt_id,
                "booking_confirmation",
                phone,
                {"doctor_id": doctor_id, "start": fmt_start(start)},
            )
            await self._audit(con, tenant_id, "book", appt_id, {"doctor_id": doctor_id})
            return 201, {
                "status": "booked",
                "appointment": {
                    "id": appt_id,
                    "doctor_id": doctor_id,
                    "start": fmt_start(start),
                    "patient_name": name,
                    "booked_for": booked_for,
                },
            }

        return await self._idempotent(tenant_id, key, {"op": "book", **req}, action)

    async def _verified_appointment(
        self, con: asyncpg.Connection, tenant_id: str, appt_id: str, phone_raw: str
    ) -> asyncpg.Record:
        phone = normalise_phone(phone_raw)
        row = await con.fetchrow(
            "SELECT * FROM appointments WHERE tenant_id=$1 AND id=$2 FOR UPDATE",
            tenant_id,
            appt_id,
        )
        # Same error for "no such booking" and "wrong phone", so ids cannot be probed.
        if row is None or row["phone"] != phone:
            raise BackendError("NOT_FOUND_OR_NOT_VERIFIED", 404)
        if row["status"] != "booked":
            raise BackendError("ALREADY_CANCELLED", 409)
        return row

    async def cancel(
        self, tenant_id: str, key: str, appt_id: str, req: dict[str, Any]
    ) -> tuple[int, dict[str, Any]]:
        async def action(con: asyncpg.Connection) -> tuple[int, dict[str, Any]]:
            row = await self._verified_appointment(
                con, tenant_id, appt_id, str(req.get("phone") or "")
            )
            await con.execute(
                "UPDATE appointments SET status='cancelled', updated_at=now() "
                "WHERE tenant_id=$1 AND id=$2",
                tenant_id,
                appt_id,
            )
            await self._notify(
                con,
                tenant_id,
                appt_id,
                "cancellation",
                row["phone"],
                {"start": fmt_start(row["start_at"])},
            )
            await self._audit(con, tenant_id, "cancel", appt_id, {})
            return 200, {
                "status": "cancelled",
                "appointment": {
                    "id": appt_id,
                    "doctor_id": row["doctor_id"],
                    "start": fmt_start(row["start_at"]),
                },
            }

        return await self._idempotent(
            tenant_id, key, {"op": "cancel", "id": appt_id, **req}, action
        )

    async def reschedule(
        self, tenant_id: str, key: str, appt_id: str, req: dict[str, Any]
    ) -> tuple[int, dict[str, Any]]:
        async def action(con: asyncpg.Connection) -> tuple[int, dict[str, Any]]:
            row = await self._verified_appointment(
                con, tenant_id, appt_id, str(req.get("phone") or "")
            )
            new_start = parse_start(str(req.get("new_start") or ""))
            doctor_id = str(row["doctor_id"])
            if new_start == row["start_at"]:
                raise BackendError("SAME_SLOT", 409)
            call_id = req.get("call_id")
            await self._lock_slot(con, tenant_id, doctor_id, new_start)
            await self._check_slot_free(
                con, tenant_id, doctor_id, new_start, str(call_id) if call_id else None
            )
            await con.execute(
                "UPDATE appointments SET start_at=$3, updated_at=now() "
                "WHERE tenant_id=$1 AND id=$2",
                tenant_id,
                appt_id,
                new_start,
            )
            await con.execute(
                "DELETE FROM slot_holds WHERE tenant_id=$1 AND doctor_id=$2 AND start_at=$3",
                tenant_id,
                doctor_id,
                new_start,
            )
            await self._notify(
                con,
                tenant_id,
                appt_id,
                "reschedule",
                row["phone"],
                {"old_start": fmt_start(row["start_at"]), "start": fmt_start(new_start)},
            )
            await self._audit(
                con,
                tenant_id,
                "reschedule",
                appt_id,
                {"from": fmt_start(row["start_at"]), "to": fmt_start(new_start)},
            )
            return 200, {
                "status": "rescheduled",
                "appointment": {
                    "id": appt_id,
                    "doctor_id": doctor_id,
                    "start": fmt_start(new_start),
                    "old_start": fmt_start(row["start_at"]),
                },
            }

        return await self._idempotent(
            tenant_id, key, {"op": "reschedule", "id": appt_id, **req}, action
        )

    async def add_waitlist(self, tenant_id: str, req: dict[str, Any]) -> dict[str, Any]:
        phone = normalise_phone(str(req.get("phone") or ""))
        wid = _new_id("W")
        async with self.pool.acquire() as con:
            await self._doctor(con, tenant_id, str(req.get("doctor_id")))
            await con.execute(
                "INSERT INTO waitlist (tenant_id, id, doctor_id, wanted_date, patient_name, phone) "
                "VALUES ($1,$2,$3,$4,$5,$6)",
                tenant_id,
                wid,
                req["doctor_id"],
                dt.date.fromisoformat(str(req["date"])),
                str(req.get("patient_name") or "")[:80],
                phone,
            )
        return {"status": "waitlisted", "waitlist_id": wid}

    async def add_leave(self, tenant_id: str, doctor_id: str, day: dt.date) -> None:
        await self.pool.execute(
            "INSERT INTO doctor_leaves VALUES ($1,$2,$3) ON CONFLICT DO NOTHING",
            tenant_id,
            doctor_id,
            day,
        )

    async def outbox(self, tenant_id: str) -> list[dict[str, Any]]:
        rows = await self.pool.fetch(
            "SELECT appointment_id, kind, channel, payload FROM notification_outbox "
            "WHERE tenant_id=$1 ORDER BY id",
            tenant_id,
        )
        return [{**dict(r), "payload": json.loads(r["payload"])} for r in rows]

    async def _notify(
        self,
        con: asyncpg.Connection,
        tenant_id: str,
        appt_id: str,
        kind: str,
        phone: str,
        payload: dict[str, Any],
    ) -> None:
        await con.execute(
            "INSERT INTO notification_outbox (tenant_id, appointment_id, kind, channel, phone, "
            "payload) VALUES ($1,$2,$3,'whatsapp_or_sms',$4,$5::jsonb)",
            tenant_id,
            appt_id,
            kind,
            phone,
            json.dumps(payload),
        )

    async def _audit(
        self,
        con: asyncpg.Connection,
        tenant_id: str,
        action: str,
        entity: str,
        detail: dict[str, Any],
    ) -> None:
        await con.execute(
            "INSERT INTO audit_log (tenant_id, action, entity_id, detail) "
            "VALUES ($1,$2,$3,$4::jsonb)",
            tenant_id,
            action,
            entity,
            json.dumps(detail),
        )
