"""Shared fixtures.

PostgreSQL tests use ``MIVA_TEST_DATABASE_URL``. Without it they are skipped, unless
``MIVA_REQUIRE_POSTGRES=1`` (set in CI), which turns the skip into a failure.
"""

from __future__ import annotations

import datetime as dt
import os
from collections.abc import AsyncIterator

import asyncpg
import pytest

from miva_mock_backend.store import IST, Store, StoreConfig

# Monday 21 December 2026, 09:00 IST: a fixed "now" so slot tests are repeatable.
FIXED_NOW = dt.datetime(2026, 12, 21, 9, 0, tzinfo=IST)

_TABLES = (
    "audit_log, notification_outbox, waitlist, idempotency_keys, slot_holds, appointments, "
    "clinic_holidays, doctor_leaves, doctor_schedules, doctors, clinics, tenants"
)


class MutableClock:
    def __init__(self, now: dt.datetime) -> None:
        self.now = now

    def __call__(self) -> dt.datetime:
        return self.now

    def advance(self, **kwargs: float) -> None:
        self.now += dt.timedelta(**kwargs)


@pytest.fixture
def clock() -> MutableClock:
    return MutableClock(FIXED_NOW)


def _db_url() -> str:
    url = os.environ.get("MIVA_TEST_DATABASE_URL")
    if not url:
        if os.environ.get("MIVA_REQUIRE_POSTGRES") == "1":
            pytest.fail("MIVA_REQUIRE_POSTGRES=1 but MIVA_TEST_DATABASE_URL is not set")
        pytest.skip("MIVA_TEST_DATABASE_URL not set")
    return url


@pytest.fixture
async def store(clock: MutableClock) -> AsyncIterator[Store]:
    pool = await asyncpg.create_pool(_db_url(), min_size=2, max_size=20)
    async with pool.acquire() as con:
        await con.execute(f"DROP TABLE IF EXISTS {_TABLES} CASCADE")
    st = Store(pool, clock, StoreConfig(hold_seconds=300))
    await st.create_schema()
    await st.seed()
    try:
        yield st
    finally:
        await pool.close()
