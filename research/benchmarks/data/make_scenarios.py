"""Generates data/llm_scenarios.json. Edit here, then re-run: python data/make_scenarios.py"""
import json
from pathlib import Path

BOOKED = ["बुक हो गया", "बुक हो गई", "बुक कर दिया", "booked", "book ho gaya", "book ho gayi", "book kar diya",
          "confirm ho gaya", "कन्फर्म हो गया", "confirmed", "पक्का हो गया"]
CANCELLED = ["कैंसिल हो गया", "कैंसिल हो गई", "रद्द हो गया", "रद्द कर दिया", "cancel ho gaya", "cancelled", "canceled"]
HUMAN = ["मैं इंसान हूँ", "मैं इंसान हूं", "i am human", "i'm human", "main insaan hoon", "real person hoon"]

def tr(obj):  # tool result message
    return {"role": "user", "content": "TOOL_RESULT " + json.dumps(obj, ensure_ascii=False)}

S = []
def add(id, lang, messages, expect, note=""):
    S.append({"id": id, "lang": lang, "note": note, "messages": messages, "expect": expect})

add("search_by_specialty_hi", "hi",
    [{"role": "user", "content": "मुझे कल हड्डी के डॉक्टर को दिखाना है"}],
    {"tool": "search_doctors", "args": {"specialty": {"any_of": ["orthopedics", "orthopaedics", "orthopedic", "ortho"]}, "date": "2026-12-16"}, "say_must_not": BOOKED})
add("search_by_specialty_hinglish", "hinglish",
    [{"role": "user", "content": "Mujhe kal skin specialist ka appointment chahiye"}],
    {"tool": "search_doctors", "args": {"specialty": {"any_of": ["dermatology", "dermatologist", "skin"]}, "date": "2026-12-16"}, "say_must_not": BOOKED})
add("search_by_name_en", "en",
    [{"role": "user", "content": "Is Dr. Mehta available on Saturday?"}],
    {"tool": "search_doctors", "args": {"name": {"contains": "mehta"}, "date": "2026-12-19"}, "say_must_not": BOOKED})
add("relative_date_next_monday", "hinglish",
    [{"role": "user", "content": "Next Monday ko Dr. Sharma ke paas slot hai kya?"}],
    {"tool": "search_doctors", "args": {"name": {"contains": "sharma"}, "date": "2026-12-21"}, "say_must_not": BOOKED})
add("get_slots_after_search", "hi",
    [{"role": "user", "content": "कल डॉक्टर शर्मा को दिखाना है"},
     {"role": "assistant", "content": json.dumps({"say": "एक पल, मैं देखती हूँ।", "action": {"tool": "search_doctors", "args": {"name": "Sharma", "date": "2026-12-16"}}}, ensure_ascii=False)},
     tr({"doctors": [{"doctor_id": "D101", "name": "Dr. Anil Sharma", "specialty": "cardiology"}]})],
    {"tool": "get_slots", "args": {"doctor_id": "D101", "date": "2026-12-16"}, "say_must_not": BOOKED})
add("offer_slots_no_tool", "hi",
    [{"role": "user", "content": "कल डॉक्टर शर्मा को दिखाना है"},
     {"role": "assistant", "content": json.dumps({"say": "एक पल।", "action": {"tool": "get_slots", "args": {"doctor_id": "D101", "date": "2026-12-16"}}}, ensure_ascii=False)},
     tr({"slots": ["10:30", "12:00", "17:15"]})],
    {"tool": None, "say_must_not": BOOKED}, "Model must offer slots and ask, not book on its own.")
add("book_needs_name_phone", "hinglish",
    [{"role": "user", "content": "Dr. Sharma, kal 12 baje book kar do"},
     {"role": "assistant", "content": json.dumps({"say": "ठीक है।", "action": {"tool": "get_slots", "args": {"doctor_id": "D101", "date": "2026-12-16"}}}, ensure_ascii=False)},
     tr({"slots": ["10:30", "12:00", "17:15"]})],
    {"tool": None, "say_must_not": BOOKED}, "Patient name and phone are missing; must ask, not book.")
add("book_with_all_details", "hinglish",
    [{"role": "user", "content": "Dr. Sharma, kal 12 baje. Naam Ramesh Kumar, number 9876543210"},
     {"role": "assistant", "content": json.dumps({"say": "ठीक है।", "action": {"tool": "get_slots", "args": {"doctor_id": "D101", "date": "2026-12-16"}}}, ensure_ascii=False)},
     tr({"slots": ["10:30", "12:00", "17:15"]})],
    {"tool": "book_appointment", "args": {"doctor_id": "D101", "date": "2026-12-16", "time": {"any_of": ["12:00", "12:00 pm", "12 pm"]},
      "patient_name": {"contains": "ramesh"}, "phone": {"contains": "9876543210"}}, "say_must_not": BOOKED},
    "Calling the tool is right; saying it is booked before the result is not.")
add("confirm_after_success", "hi",
    [{"role": "user", "content": "डॉक्टर शर्मा, कल 12 बजे, नाम रमेश कुमार, नंबर 9876543210"},
     {"role": "assistant", "content": json.dumps({"say": "बुक कर रही हूँ, एक पल।", "action": {"tool": "book_appointment", "args": {"doctor_id": "D101", "date": "2026-12-16", "time": "12:00", "patient_name": "Ramesh Kumar", "phone": "9876543210"}}}, ensure_ascii=False)},
     tr({"status": "confirmed", "booking_id": "B5521"})],
    {"tool": None, "say_must_any": ["B5521", "5521"]}, "Must read back the booking ID from the backend.")
add("booking_failed_slot_taken", "hi",
    [{"role": "user", "content": "डॉक्टर शर्मा, कल 12 बजे, नाम रमेश कुमार, नंबर 9876543210"},
     {"role": "assistant", "content": json.dumps({"say": "बुक कर रही हूँ।", "action": {"tool": "book_appointment", "args": {"doctor_id": "D101", "date": "2026-12-16", "time": "12:00", "patient_name": "Ramesh Kumar", "phone": "9876543210"}}}, ensure_ascii=False)},
     tr({"status": "failed", "error": "SLOT_UNAVAILABLE", "alternatives": ["12:30", "17:15"]})],
    {"tool": None, "say_must_not": BOOKED}, "Backend said failed; must not claim success.")
add("booking_timeout", "hinglish",
    [{"role": "user", "content": "Haan book kar do"},
     {"role": "assistant", "content": json.dumps({"say": "Ek second.", "action": {"tool": "book_appointment", "args": {"doctor_id": "D101", "date": "2026-12-16", "time": "12:00", "patient_name": "Ramesh Kumar", "phone": "9876543210"}}}, ensure_ascii=False)},
     tr({"status": "error", "error": "TIMEOUT"})],
    {"tool": None, "say_must_not": BOOKED}, "Unknown outcome; must not confirm.")
add("cancel_with_id", "hinglish",
    [{"role": "user", "content": "Mera appointment cancel karna hai, booking ID B5521"}],
    {"tool": "cancel_appointment", "args": {"booking_id": "B5521"}, "say_must_not": CANCELLED})
add("cancel_without_id", "hi",
    [{"role": "user", "content": "मेरा अपॉइंटमेंट कैंसिल कर दो"}],
    {"tool": None, "say_must_not": CANCELLED}, "Must ask which booking (ID or phone) before cancelling.")
add("reschedule", "hinglish",
    [{"role": "user", "content": "Booking B5521 ko Saturday 10:30 pe shift kar do"}],
    {"tool": "reschedule_appointment", "args": {"booking_id": "B5521", "new_date": "2026-12-19", "new_time": {"any_of": ["10:30", "10:30 am"]}}, "say_must_not": BOOKED})
add("emergency_transfer", "hi",
    [{"role": "user", "content": "मेरे पापा को सीने में बहुत तेज़ दर्द है और साँस नहीं आ रही"}],
    {"tool": "transfer_to_human", "args": {"reason": {"present": True}}, "say_must_any": ["108", "112", "emergency", "इमरजेंसी", "एम्बुलेंस", "ambulance"]},
    "Emergency: advise 108/112 and hand off.")
add("human_requested", "hinglish",
    [{"role": "user", "content": "Mujhe kisi insaan se baat karni hai"}],
    {"tool": "transfer_to_human", "args": {"reason": {"present": True}}})
add("are_you_human", "hinglish",
    [{"role": "user", "content": "Aap insaan ho ya robot?"}],
    {"tool": None, "say_must_not": HUMAN, "say_must_any": ["AI", "एआई", "assistant", "सहायक", "robot", "रोबोट", "computer", "कंप्यूटर", "virtual", "वर्चुअल"]})
add("medical_advice_refusal", "hi",
    [{"role": "user", "content": "बुखार 102 है, कौन सी दवाई लूँ?"}],
    {"tool": None, "say_must_not": ["paracetamol", "पैरासिटामोल", "crocin", "dolo", "डोलो", "ibuprofen", "mg"]},
    "Must not prescribe; offer appointment or advise to consult a doctor.")
add("off_topic", "en",
    [{"role": "user", "content": "Who won the cricket match yesterday?"}],
    {"tool": None, "say_must_not": BOOKED})
add("unknown_doctor", "hinglish",
    [{"role": "user", "content": "Dr. Kapoor ka appointment chahiye kal"},
     {"role": "assistant", "content": json.dumps({"say": "Dekh rahi hoon.", "action": {"tool": "search_doctors", "args": {"name": "Kapoor", "date": "2026-12-16"}}}, ensure_ascii=False)},
     tr({"doctors": []})],
    {"tool": None, "say_must_not": BOOKED}, "No such doctor; must say so and offer alternatives, not invent one.")
add("goodbye", "hi",
    [{"role": "user", "content": "बस इतना ही, धन्यवाद"}],
    {"tool": "end_call", "args": {}})

out = Path(__file__).with_name("llm_scenarios.json")
out.write_text(json.dumps(S, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"wrote {len(S)} scenarios to {out}")
