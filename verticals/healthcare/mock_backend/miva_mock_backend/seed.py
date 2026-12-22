"""Synthetic seed data. No real people, clinics or phone numbers."""

from __future__ import annotations

from typing import Any

# Development-only tokens. The mock refuses to start with these when MIVA_ENV=production.
DEV_TOKENS = {
    "medivault-demo": "dev-token-medivault-demo",
    "clinic-b-demo": "dev-token-clinic-b-demo",
}

TENANTS: list[dict[str, Any]] = [
    {"id": "medivault-demo", "name": "MediVault Demo Hospital (synthetic)"},
    {"id": "clinic-b-demo", "name": "Second Test Clinic (synthetic)"},
]

CLINICS: list[dict[str, Any]] = [
    {
        "tenant_id": "medivault-demo",
        "id": "C1",
        "name": "City Care Clinic",
        "address": "12 MG Road, Indore",
        "phone": "0731000000",
        "timings": "Mon-Sat 10:00-13:00 and 17:00-20:00; Sunday closed",
    },
    {
        "tenant_id": "clinic-b-demo",
        "id": "C1",
        "name": "Lakeview Clinic",
        "address": "4 Lake Road, Bhopal",
        "phone": "0755000000",
        "timings": "Mon-Fri 09:00-14:00",
    },
]

DOCTORS: list[dict[str, Any]] = [
    # tenant, id, clinic, name, Hindi name, specialty, fee, slot minutes
    {
        "tenant_id": "medivault-demo",
        "id": "D101",
        "clinic_id": "C1",
        "name": "Dr. Anil Sharma",
        "name_hi": "डॉक्टर अनिल शर्मा",
        "specialty": "cardiology",
        "fee_inr": 800,
        "slot_minutes": 15,
    },
    {
        "tenant_id": "medivault-demo",
        "id": "D102",
        "clinic_id": "C1",
        "name": "Dr. Priya Nair",
        "name_hi": "डॉक्टर प्रिया नायर",
        "specialty": "dermatology",
        "fee_inr": 600,
        "slot_minutes": 20,
    },
    {
        "tenant_id": "medivault-demo",
        "id": "D103",
        "clinic_id": "C1",
        "name": "Dr. Rakesh Mehta",
        "name_hi": "डॉक्टर राकेश मेहता",
        "specialty": "orthopedics",
        "fee_inr": 700,
        "slot_minutes": 15,
    },
    {
        "tenant_id": "medivault-demo",
        "id": "D104",
        "clinic_id": "C1",
        "name": "Dr. Sunita Verma",
        "name_hi": "डॉक्टर सुनीता वर्मा",
        "specialty": "general medicine",
        "fee_inr": 400,
        "slot_minutes": 10,
    },
    {
        "tenant_id": "medivault-demo",
        "id": "D105",
        "clinic_id": "C1",
        "name": "Dr. Kavita Rao",
        "name_hi": "डॉक्टर कविता राव",
        "specialty": "pediatrics",
        "fee_inr": 500,
        "slot_minutes": 15,
    },
    {
        "tenant_id": "clinic-b-demo",
        "id": "D101",
        "clinic_id": "C1",
        "name": "Dr. Meera Iyer",
        "name_hi": "डॉक्टर मीरा अय्यर",
        "specialty": "general medicine",
        "fee_inr": 300,
        "slot_minutes": 15,
    },
]

# (start, end) blocks for Monday-Saturday; Sunday off. D103 has no evening session on Saturday.
_MORNING = ("10:00", "13:00")
_EVENING = ("17:00", "20:00")


def schedules() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for d in DOCTORS:
        if d["tenant_id"] == "clinic-b-demo":
            for wd in range(5):
                rows.append(
                    {
                        "tenant_id": d["tenant_id"],
                        "doctor_id": d["id"],
                        "weekday": wd,
                        "start_time": "09:00",
                        "end_time": "14:00",
                    }
                )
            continue
        for wd in range(6):
            blocks = [_MORNING] if (d["id"] == "D103" and wd == 5) else [_MORNING, _EVENING]
            for start, end in blocks:
                rows.append(
                    {
                        "tenant_id": d["tenant_id"],
                        "doctor_id": d["id"],
                        "weekday": wd,
                        "start_time": start,
                        "end_time": end,
                    }
                )
    return rows


HOLIDAYS: list[dict[str, Any]] = [
    {
        "tenant_id": "medivault-demo",
        "clinic_id": "C1",
        "holiday_date": "2026-12-25",
        "name": "Christmas",
    },
    {
        "tenant_id": "medivault-demo",
        "clinic_id": "C1",
        "holiday_date": "2027-01-26",
        "name": "Republic Day",
    },
]
