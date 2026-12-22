"""HTTP API for the mock appointment backend. Contract: ``../CONTRACT.md``.

Run locally:  ``uv run uvicorn miva_mock_backend.app:create_app --factory --port 8100``
(with ``PYTHONPATH=verticals/healthcare/mock_backend`` and PostgreSQL from docker compose).
"""

from __future__ import annotations

import datetime as dt
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

import asyncpg
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from miva_mock_backend.store import BackendError, Clock, Store, StoreConfig, system_clock

SPECIALTIES = ("cardiology", "dermatology", "orthopedics", "general medicine", "pediatrics")


class HoldIn(BaseModel):
    doctor_id: str = Field(max_length=20)
    start: str = Field(description="IST local time, YYYY-MM-DDTHH:MM")
    call_id: str = Field(min_length=1, max_length=100)


class BookIn(BaseModel):
    doctor_id: str = Field(max_length=20)
    start: str
    patient_name: str = Field(min_length=2, max_length=80)
    phone: str = Field(max_length=20)
    booked_for: str = Field(default="self", max_length=40)
    hold_id: str | None = Field(default=None, max_length=20)
    call_id: str | None = Field(default=None, max_length=100)


class VerifyIn(BaseModel):
    phone: str = Field(max_length=20)


class RescheduleIn(BaseModel):
    phone: str = Field(max_length=20)
    new_start: str
    call_id: str | None = Field(default=None, max_length=100)


class WaitlistIn(BaseModel):
    doctor_id: str = Field(max_length=20)
    date: dt.date
    patient_name: str = Field(min_length=2, max_length=80)
    phone: str = Field(max_length=20)


class LeaveIn(BaseModel):
    doctor_id: str = Field(max_length=20)
    date: dt.date


def get_store(request: Request) -> Store:
    st: Store = request.app.state.store
    return st


async def tenant(request: Request, authorization: Annotated[str | None, Header()] = None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "missing bearer token")
    tid = await get_store(request).tenant_for_token(authorization.removeprefix("Bearer "))
    if tid is None:
        raise HTTPException(401, "unknown token")
    return tid


Tenant = Annotated[str, Depends(tenant)]
St = Annotated[Store, Depends(get_store)]
IdemKey = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=200)]


def create_app(
    store: Store | None = None,
    *,
    database_url: str | None = None,
    clock: Clock = system_clock,
    seed_data: bool = True,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        pool: asyncpg.Pool | None = None
        if store is None:
            if os.environ.get("MIVA_ENV", "development") == "production":
                raise RuntimeError("The mock backend must never run in production")
            url = database_url or os.environ.get(
                "MIVA_DATABASE_URL", "postgresql://miva:miva@localhost:5432/miva"
            )
            pool = await asyncpg.create_pool(url, min_size=1, max_size=10)
            st = Store(pool, clock, StoreConfig())
            await st.create_schema()
            if seed_data:
                await st.seed()
            app.state.store = st
        else:
            app.state.store = store
        yield
        if pool is not None:
            await pool.close()

    app = FastAPI(
        title="MIVA mock appointment backend (synthetic data, not MediVault)",
        version="1.0.0",
        lifespan=lifespan,
    )
    if store is not None:
        app.state.store = store  # usable without running lifespan (tests, embedding)

    @app.exception_handler(BackendError)
    async def _backend_error(_: Request, exc: BackendError) -> JSONResponse:
        return JSONResponse({"error": exc.code, **exc.detail}, status_code=exc.status)

    @app.get("/v1/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok", "backend": "mock"}

    @app.get("/v1/clinics")
    async def clinics(t: Tenant, st: St) -> dict[str, Any]:
        return {"clinics": await st.clinics(t)}

    @app.get("/v1/doctors")
    async def doctors(
        t: Tenant, st: St, specialty: str | None = None, name: str | None = None
    ) -> dict[str, Any]:
        return {"doctors": await st.doctors(t, specialty, name), "specialties": SPECIALTIES}

    @app.get("/v1/doctors/{doctor_id}/slots")
    async def slots(
        doctor_id: str, date: dt.date, t: Tenant, st: St, call_id: str | None = None
    ) -> dict[str, Any]:
        return await st.available_slots(t, doctor_id, date, call_id)

    @app.post("/v1/holds", status_code=201)
    async def hold(body: HoldIn, t: Tenant, st: St) -> dict[str, Any]:
        return await st.create_hold(t, body.doctor_id, body.start, body.call_id)

    @app.delete("/v1/holds/{hold_id}", status_code=204)
    async def release(hold_id: str, t: Tenant, st: St) -> None:
        await st.release_hold(t, hold_id)

    @app.post("/v1/appointments")
    async def book(body: BookIn, t: Tenant, st: St, key: IdemKey) -> JSONResponse:
        status, out = await st.book(t, key, body.model_dump())
        return JSONResponse(out, status_code=status)

    @app.post("/v1/appointments/lookup")
    async def lookup(body: VerifyIn, t: Tenant, st: St) -> dict[str, Any]:
        return {"appointments": await st.appointments_for_phone(t, body.phone)}

    @app.post("/v1/appointments/{appt_id}/cancel")
    async def cancel(appt_id: str, body: VerifyIn, t: Tenant, st: St, key: IdemKey) -> JSONResponse:
        status, out = await st.cancel(t, key, appt_id, body.model_dump())
        return JSONResponse(out, status_code=status)

    @app.post("/v1/appointments/{appt_id}/reschedule")
    async def reschedule(
        appt_id: str, body: RescheduleIn, t: Tenant, st: St, key: IdemKey
    ) -> JSONResponse:
        status, out = await st.reschedule(t, key, appt_id, body.model_dump())
        return JSONResponse(out, status_code=status)

    @app.post("/v1/waitlist", status_code=201)
    async def waitlist(body: WaitlistIn, t: Tenant, st: St) -> dict[str, Any]:
        return await st.add_waitlist(t, body.model_dump(mode="json"))

    @app.post("/v1/admin/leaves", status_code=204)
    async def leave(body: LeaveIn, t: Tenant, st: St) -> None:
        await st.add_leave(t, body.doctor_id, body.date)

    @app.get("/v1/admin/outbox")
    async def outbox(t: Tenant, st: St) -> dict[str, Any]:
        return {"notifications": await st.outbox(t)}

    return app
