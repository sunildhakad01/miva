from __future__ import annotations

from typing import Any

from miva_mock_backend.store import Store

T = "medivault-demo"


class StoreScenarioDB:
    def __init__(self, store: Store) -> None:
        self.store = store
        self.n = 0

    async def reset(self) -> None:
        await self.store.pool.execute(
            "TRUNCATE appointments, slot_holds, idempotency_keys, waitlist, notification_outbox,"
            " audit_log, doctor_leaves"
        )

    async def seed_booking(self, booking: dict[str, str]) -> None:
        self.n += 1
        code, body = await self.store.book(T, f"seed-{self.n}", dict(booking))
        assert code == 201, body

    async def bookings_for(self, phone: str) -> list[dict[str, Any]]:
        return await self.store.appointments_for_phone(T, phone)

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
