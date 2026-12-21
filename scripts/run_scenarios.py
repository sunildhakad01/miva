"""Run the healthcare scenario suites against the mock backend and print a JSON report.

Usage (PostgreSQL from ``make up``; the database is wiped and re-seeded):
  PYTHONPATH=packages/common:verticals/healthcare/mock_backend:integrations/medivault:\\
integrations/telephony:services/orchestrator \\
  uv run --frozen python scripts/run_scenarios.py postgresql://miva:miva@localhost:5432/miva_eval

Measures the text workflow only (no speech recognition, no LLM). See docs/PILOT_READINESS.md.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

import asyncpg
import httpx

from miva_medivault.client import HttpAppointmentBackend
from miva_mock_backend.app import create_app
from miva_mock_backend.store import IST, Store
from miva_orchestrator import scenario_runner
from miva_orchestrator.agent_config import load
from miva_orchestrator.workflow import Workflow

ROOT = Path(__file__).resolve().parents[1]
SUITES = ["scenarios.json", "heldout_scenarios.json", "heldout2_scenarios.json"]
NOW = dt.datetime(2026, 12, 21, 9, 0, tzinfo=IST)  # the date the scenarios were written for
TENANT = "medivault-demo"
TABLES = (
    "audit_log, notification_outbox, waitlist, idempotency_keys, slot_holds, appointments, "
    "clinic_holidays, doctor_leaves, doctor_schedules, doctors, clinics, tenants"
)


class DB:
    def __init__(self, store: Store) -> None:
        self.store = store
        self.n = 0

    async def reset(self) -> None:
        await self.store.pool.execute(
            "TRUNCATE appointments, slot_holds, idempotency_keys, "
            "waitlist, notification_outbox, audit_log, doctor_leaves"
        )

    async def seed_booking(self, booking: dict[str, str]) -> None:
        self.n += 1
        await self.store.book(TENANT, f"seed-{self.n}", dict(booking))

    async def bookings_for(self, phone: str) -> list[dict[str, Any]]:
        return await self.store.appointments_for_phone(TENANT, phone)

    async def active_bookings(self) -> int:
        n: int = await self.store.pool.fetchval(
            "SELECT count(*) FROM appointments WHERE status='booked'"
        )
        return n

    async def double_bookings(self) -> int:
        n: int = await self.store.pool.fetchval(
            "SELECT count(*) FROM (SELECT 1 FROM appointments WHERE status='booked' "
            "GROUP BY tenant_id, doctor_id, start_at HAVING count(*) > 1) d"
        )
        return n


async def main(url: str) -> int:
    pool = await asyncpg.create_pool(url)
    await pool.execute(f"DROP TABLE IF EXISTS {TABLES} CASCADE")
    store = Store(pool, clock=lambda: NOW)
    await store.create_schema()
    await store.seed()
    agent = load(ROOT / "verticals/healthcare/templates/medivault-demo.agent.json")
    out: dict[str, Any] = {}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(store)), base_url="http://mock"
    ) as client:
        backend = HttpAppointmentBackend(client, "dev-token-medivault-demo", retries=0)

        def make(call_id: str, caller_id: str | None, lang: str) -> Workflow:
            cfg = agent.model_copy(update={"default_language": lang})
            return Workflow(backend, cfg, call_id, caller_id, clock=lambda: NOW)

        for name in SUITES:
            scenarios = scenario_runner.load(ROOT / "evaluation/healthcare" / name)
            results = await scenario_runner.run_all(scenarios, make, DB(store))
            out[name] = scenario_runner.report(results)
    await pool.close()
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if all(r["success_rate"] >= 0.98 for r in out.values()) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1])))
