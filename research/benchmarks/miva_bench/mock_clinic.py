"""Tiny in-memory clinic backend for local test calls. Not the real MediVault API.

The backend decides whether a booking succeeded; the agent only reports what it returns.
"""

from __future__ import annotations

import itertools

DOCTORS = [
    {"doctor_id": "D101", "name": "Dr. Anil Sharma", "specialty": "cardiology"},
    {"doctor_id": "D102", "name": "Dr. Priya Nair", "specialty": "dermatology"},
    {"doctor_id": "D103", "name": "Dr. Rakesh Mehta", "specialty": "orthopedics"},
    {"doctor_id": "D104", "name": "Dr. Sunita Verma", "specialty": "general medicine"},
]
_SYNONYMS = {"skin": "dermatology", "dermatologist": "dermatology", "heart": "cardiology", "cardiologist": "cardiology",
             "bone": "orthopedics", "ortho": "orthopedics", "orthopaedics": "orthopedics", "general": "general medicine"}
DEFAULT_SLOTS = ["10:30", "12:00", "17:15"]


class MockClinic:
    def __init__(self):
        self.bookings: dict[str, dict] = {}
        self.taken: set[tuple[str, str, str]] = set()
        self._ids = (f"B{n}" for n in itertools.count(5521))

    def search_doctors(self, specialty=None, name=None, date=None, **_):
        res = DOCTORS
        if specialty:
            sp = _SYNONYMS.get(str(specialty).lower(), str(specialty).lower())
            res = [d for d in res if sp in d["specialty"] or d["specialty"] in sp]
        if name:
            n = str(name).lower().replace("dr.", "").replace("dr ", "").strip()
            res = [d for d in res if n and n in d["name"].lower()]
        return {"doctors": res}

    def get_slots(self, doctor_id=None, date=None, **_):
        if doctor_id not in {d["doctor_id"] for d in DOCTORS}:
            return {"status": "failed", "error": "UNKNOWN_DOCTOR"}
        return {"slots": [s for s in DEFAULT_SLOTS if (doctor_id, date, s) not in self.taken]}

    def book_appointment(self, doctor_id=None, date=None, time=None, patient_name=None, phone=None, **_):
        digits = "".join(ch for ch in str(phone or "") if ch.isdigit())
        if not all([doctor_id, date, time, patient_name]) or len(digits) != 10:
            return {"status": "failed", "error": "MISSING_OR_INVALID_FIELDS"}
        if time not in DEFAULT_SLOTS or (doctor_id, date, time) in self.taken:
            return {"status": "failed", "error": "SLOT_UNAVAILABLE", "alternatives": self.get_slots(doctor_id, date).get("slots", [])}
        bid = next(self._ids)
        self.taken.add((doctor_id, date, time))
        self.bookings[bid] = {"doctor_id": doctor_id, "date": date, "time": time, "patient_name": patient_name, "phone": digits}
        return {"status": "confirmed", "booking_id": bid}

    def cancel_appointment(self, booking_id=None, **_):
        b = self.bookings.pop(str(booking_id).upper(), None)
        if not b:
            return {"status": "failed", "error": "BOOKING_NOT_FOUND"}
        self.taken.discard((b["doctor_id"], b["date"], b["time"]))
        return {"status": "cancelled", "booking_id": str(booking_id).upper()}

    def reschedule_appointment(self, booking_id=None, new_date=None, new_time=None, **_):
        b = self.bookings.get(str(booking_id).upper())
        if not b:
            return {"status": "failed", "error": "BOOKING_NOT_FOUND"}
        if new_time not in DEFAULT_SLOTS or (b["doctor_id"], new_date, new_time) in self.taken:
            return {"status": "failed", "error": "SLOT_UNAVAILABLE"}
        self.taken.discard((b["doctor_id"], b["date"], b["time"]))
        b.update(date=new_date, time=new_time)
        self.taken.add((b["doctor_id"], new_date, new_time))
        return {"status": "rescheduled", "booking_id": str(booking_id).upper()}

    def transfer_to_human(self, reason=None, **_):
        return {"status": "transfer_requested", "note": "Local test: no human is connected."}

    def end_call(self, reason=None, **_):
        return {"status": "ended"}

    def call(self, tool: str, args: dict) -> dict:
        fn = getattr(self, tool, None)
        if tool.startswith("_") or tool == "call" or not callable(fn):
            return {"status": "failed", "error": f"UNKNOWN_TOOL {tool}"}
        try:
            return fn(**(args or {}))
        except Exception as e:  # never let a bad tool call crash the call
            return {"status": "failed", "error": f"{type(e).__name__}: {e}"}
