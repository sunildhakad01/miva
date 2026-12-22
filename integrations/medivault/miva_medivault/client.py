"""Typed client for the appointment API (``verticals/healthcare/mock_backend/CONTRACT.md``).

Failure model, which the workflow relies on:
- ``Rejected``: the backend answered and said no (slot taken, not verified, ...). Safe to tell the
  caller exactly that.
- ``BackendUnavailable``: timeout, network error, 5xx or open circuit. The outcome of a mutating
  call is unknown, so the agent must never claim success; it may retry with the *same*
  idempotency key, which cannot create a second booking.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any, Protocol

import httpx


class Rejected(Exception):
    def __init__(self, code: str, status: int, body: dict[str, Any]) -> None:
        super().__init__(code)
        self.code = code
        self.status = status
        self.body = body


class BackendUnavailable(Exception):
    pass


class AppointmentBackend(Protocol):
    async def doctors(
        self, specialty: str | None = None, name: str | None = None
    ) -> list[dict[str, Any]]: ...

    async def clinics(self) -> list[dict[str, Any]]: ...

    async def slots(self, doctor_id: str, date: str, call_id: str) -> dict[str, Any]: ...

    async def hold(self, doctor_id: str, start: str, call_id: str) -> dict[str, Any]: ...

    async def release_hold(self, hold_id: str) -> None: ...

    async def book(
        self,
        key: str,
        doctor_id: str,
        start: str,
        patient_name: str,
        phone: str,
        booked_for: str,
        hold_id: str | None,
        call_id: str,
    ) -> dict[str, Any]: ...

    async def lookup(self, phone: str) -> list[dict[str, Any]]: ...

    async def cancel(self, key: str, appointment_id: str, phone: str) -> dict[str, Any]: ...

    async def reschedule(
        self, key: str, appointment_id: str, phone: str, new_start: str, call_id: str
    ) -> dict[str, Any]: ...

    async def waitlist(
        self, doctor_id: str, date: str, patient_name: str, phone: str
    ) -> dict[str, Any]: ...


class CircuitBreaker:
    """Opens after ``threshold`` consecutive failures; half-opens after ``cooldown`` seconds."""

    def __init__(self, threshold: int = 5, cooldown: float = 30.0) -> None:
        self.threshold = threshold
        self.cooldown = cooldown
        self.failures = 0
        self.opened_at: float | None = None

    def allow(self) -> bool:
        if self.opened_at is None:
            return True
        return time.monotonic() - self.opened_at >= self.cooldown

    def success(self) -> None:
        self.failures, self.opened_at = 0, None

    def failure(self) -> None:
        self.failures += 1
        if self.failures >= self.threshold:
            self.opened_at = time.monotonic()


class HttpAppointmentBackend:
    def __init__(
        self,
        client: httpx.AsyncClient,
        token: str,
        *,
        timeout: float = 3.0,
        retries: int = 2,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        self.client = client
        self.headers = {"Authorization": f"Bearer {token}"}
        self.timeout = timeout
        self.retries = retries
        self.breaker = breaker or CircuitBreaker()

    async def _req(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
        key: str | None = None,
    ) -> dict[str, Any]:
        """Send a request. Reads and idempotent writes (with a key) are retried."""
        if not self.breaker.allow():
            raise BackendUnavailable("circuit open")
        headers = dict(self.headers)
        if key is not None:
            headers["Idempotency-Key"] = key
        retryable = method == "GET" or key is not None
        attempts = 1 + (self.retries if retryable else 0)
        last: Exception | None = None
        for attempt in range(attempts):
            try:
                r = await self.client.request(
                    method, path, json=json, params=params, headers=headers, timeout=self.timeout
                )
            except httpx.HTTPError as exc:
                last = exc
            else:
                if r.status_code >= 500:
                    last = BackendUnavailable(f"HTTP {r.status_code}")
                else:
                    self.breaker.success()
                    body: dict[str, Any] = r.json() if r.content else {}
                    if r.status_code >= 400:
                        raise Rejected(str(body.get("error", r.status_code)), r.status_code, body)
                    return body
            if attempt + 1 < attempts:
                await asyncio.sleep(0.2 * (2**attempt))
        self.breaker.failure()
        raise BackendUnavailable(str(last))

    async def doctors(
        self, specialty: str | None = None, name: str | None = None
    ) -> list[dict[str, Any]]:
        params = {k: v for k, v in (("specialty", specialty), ("name", name)) if v}
        out: list[dict[str, Any]] = (await self._req("GET", "/v1/doctors", params=params))[
            "doctors"
        ]
        return out

    async def clinics(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = (await self._req("GET", "/v1/clinics"))["clinics"]
        return out

    async def slots(self, doctor_id: str, date: str, call_id: str) -> dict[str, Any]:
        return await self._req(
            "GET", f"/v1/doctors/{doctor_id}/slots", params={"date": date, "call_id": call_id}
        )

    async def hold(self, doctor_id: str, start: str, call_id: str) -> dict[str, Any]:
        return await self._req(
            "POST", "/v1/holds", json={"doctor_id": doctor_id, "start": start, "call_id": call_id}
        )

    async def release_hold(self, hold_id: str) -> None:
        await self._req("DELETE", f"/v1/holds/{hold_id}")

    async def book(
        self,
        key: str,
        doctor_id: str,
        start: str,
        patient_name: str,
        phone: str,
        booked_for: str,
        hold_id: str | None,
        call_id: str,
    ) -> dict[str, Any]:
        return await self._req(
            "POST",
            "/v1/appointments",
            key=key,
            json={
                "doctor_id": doctor_id,
                "start": start,
                "patient_name": patient_name,
                "phone": phone,
                "booked_for": booked_for,
                "hold_id": hold_id,
                "call_id": call_id,
            },
        )

    async def lookup(self, phone: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = (
            await self._req("POST", "/v1/appointments/lookup", json={"phone": phone})
        )["appointments"]
        return out

    async def cancel(self, key: str, appointment_id: str, phone: str) -> dict[str, Any]:
        return await self._req(
            "POST", f"/v1/appointments/{appointment_id}/cancel", key=key, json={"phone": phone}
        )

    async def reschedule(
        self, key: str, appointment_id: str, phone: str, new_start: str, call_id: str
    ) -> dict[str, Any]:
        return await self._req(
            "POST",
            f"/v1/appointments/{appointment_id}/reschedule",
            key=key,
            json={"phone": phone, "new_start": new_start, "call_id": call_id},
        )

    async def waitlist(
        self, doctor_id: str, date: str, patient_name: str, phone: str
    ) -> dict[str, Any]:
        return await self._req(
            "POST",
            "/v1/waitlist",
            json={
                "doctor_id": doctor_id,
                "date": date,
                "patient_name": patient_name,
                "phone": phone,
            },
        )
