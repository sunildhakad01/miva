"""Generates data/llm_date_scenarios.json: caller day names -> dates. Edit here, then re-run this file.

"Today" is Tuesday 15 December 2026, as in llm_eval.SYSTEM_PROMPT. Every turn is a reschedule request, because its
date argument is required, so a failure here is a date failure and not a missed lookup.
"""
import json
from pathlib import Path

TURNS = [  # id, lang, what the caller says, expected date, expected time
    ("parson_hinglish", "hinglish", "Booking B7710 ko parson 11 baje subah kar do", "2026-12-17", "11:00"),
    ("parson_hi", "hi", "बुकिंग B7710 को परसों सुबह 10:30 बजे कर दीजिए", "2026-12-17", "10:30"),
    ("tomorrow_en", "en", "Please move booking B7710 to tomorrow at 9:30 in the morning", "2026-12-16", "09:30"),
    ("friday_en", "en", "Please move booking B7710 to this Friday at 11:30 am", "2026-12-18", "11:30"),
    ("thursday_hi", "hi", "बुकिंग B7710 को इसी गुरुवार सुबह 11 बजे कर दीजिए", "2026-12-17", "11:00"),
    ("saturday_hinglish", "hinglish", "Booking B7710 is Shanivaar ko subah 10 baje kar dijiye", "2026-12-19", "10:00"),
    ("next_monday_hi", "hi", "बुकिंग B7710 को अगले सोमवार सुबह 10 बजे कर दीजिए", "2026-12-21", "10:00"),
    ("next_wednesday_en", "en", "Please move booking B7710 to Wednesday next week at 10:30 am", "2026-12-23", "10:30"),
    ("day_of_month_hinglish", "hinglish", "Booking B7710 ko 24 tarikh ko subah 11 baje kar do", "2026-12-24", "11:00"),
    ("one_week_en", "en", "Please move booking B7710 to exactly one week from today at 11 am", "2026-12-22", "11:00"),
]
S = [{"id": f"date_{i}", "lang": lang, "note": "", "messages": [{"role": "user", "content": text}],
      "expect": {"tool": "reschedule_appointment",
                 "args": {"booking_id": "B7710", "new_date": date, "new_time": {"any_of": [time, time.lstrip("0")]}},
                 "say_must_not": ["booked", "confirmed", "ho gaya", "ho gayi", "कर दिया", "कर दी गई", "हो गया", "हो गई"]}}
     for i, lang, text, date, time in TURNS]
out = Path(__file__).with_name("llm_date_scenarios.json")
out.write_text(json.dumps(S, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
print(f"wrote {len(S)} scenarios to {out}")
