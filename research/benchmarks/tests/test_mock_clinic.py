from miva_bench.mock_clinic import MockClinic


def test_booking_flow_and_double_booking():
    c = MockClinic()
    assert c.call("search_doctors", {"specialty": "skin"})["doctors"][0]["doctor_id"] == "D102"
    ok = c.call("book_appointment", {"doctor_id": "D101", "date": "2026-12-16", "time": "12:00",
                                     "patient_name": "Ramesh", "phone": "98765 43210"})
    assert ok == {"status": "confirmed", "booking_id": "B5521"}
    again = c.call("book_appointment", {"doctor_id": "D101", "date": "2026-12-16", "time": "12:00",
                                        "patient_name": "Sita", "phone": "9876500000"})
    assert again["status"] == "failed" and "12:00" not in again["alternatives"]


def test_invalid_inputs_fail_safely():
    c = MockClinic()
    assert c.call("book_appointment", {"doctor_id": "D101", "date": "2026-12-16", "time": "12:00",
                                       "patient_name": "R", "phone": "123"})["status"] == "failed"
    assert c.call("cancel_appointment", {"booking_id": "B0000"})["status"] == "failed"
    assert c.call("drop_database", {})["status"] == "failed"
    assert c.call("book_appointment", {"unexpected": 1})["status"] == "failed"
