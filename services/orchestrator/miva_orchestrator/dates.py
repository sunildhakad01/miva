"""Natural date and time phrases in English, Hindi and Hinglish, resolved in code.

The laptop tests showed small LLMs get weekday-to-date maths wrong, so the model never does it.
Every resolved date is read back to the caller with weekday and date before booking.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field

from miva_orchestrator.text import normalise

WEEKDAYS: dict[str, int] = {}
for _i, _names in enumerate(
    (
        ("monday", "mon", "somvar", "somwar", "somvaar", "सोमवार", "सोम"),
        ("tuesday", "tue", "tues", "mangalvar", "mangalwar", "mangal", "मंगलवार", "मंगल"),
        ("wednesday", "wed", "budhvar", "budhwar", "budh", "बुधवार", "बुध"),
        (
            "thursday",
            "thu",
            "thurs",
            "guruvar",
            "guruwar",
            "brihaspativar",
            "veervar",
            "गुरुवार",
            "बृहस्पतिवार",
            "वीरवार",
        ),
        ("friday", "fri", "shukravar", "shukrawar", "shukra", "शुक्रवार", "शुक्र"),
        ("saturday", "sat", "shanivar", "shaniwar", "shani", "शनिवार", "शनि"),
        ("sunday", "sun", "ravivar", "raviwar", "itvaar", "itwar", "itwaar", "रविवार", "इतवार"),
    )
):
    for _n in _names:
        WEEKDAYS[_n] = _i

MONTHS: dict[str, int] = {}
for _i, _names in enumerate(
    (
        ("january", "jan", "जनवरी"),
        ("february", "feb", "फरवरी", "फ़रवरी"),
        ("march", "mar", "मार्च"),
        ("april", "apr", "अप्रैल"),
        ("may", "मई"),
        ("june", "jun", "जून"),
        ("july", "jul", "जुलाई"),
        ("august", "aug", "अगस्त"),
        ("september", "sep", "sept", "सितंबर", "सितम्बर"),
        ("october", "oct", "अक्टूबर", "अक्तूबर"),
        ("november", "nov", "नवंबर", "नवम्बर"),
        ("december", "dec", "दिसंबर", "दिसम्बर"),
    ),
    start=1,
):
    for _n in _names:
        MONTHS[_n] = _i

TODAY_WORDS = ("today", "aaj", "aj", "आज")
TOMORROW_WORDS = ("tomorrow", "tmrw", "kal", "कल")
DAY_AFTER = ("day after tomorrow", "parson", "parso", "parsoon", "परसों", "परसो")
NEXT_WORDS = ("next", "agle", "agla", "agli", "अगले", "अगला", "अगली", "aane wale", "आने वाले")
THIS_WORDS = ("this", "is", "isi", "इस", "इसी")
NEXT_WEEK = ("next week", "agle hafte", "agle week", "अगले हफ्ते", "अगले हफ़्ते", "अगले सप्ताह")

HOUR_WORDS: dict[str, int] = {
    "ek": 1,
    "do": 2,
    "teen": 3,
    "char": 4,
    "chaar": 4,
    "paanch": 5,
    "panch": 5,
    "chhe": 6,
    "che": 6,
    "chheh": 6,
    "saat": 7,
    "aath": 8,
    "nau": 9,
    "das": 10,
    "gyarah": 11,
    "gyara": 11,
    "barah": 12,
    "baarah": 12,
    "bara": 12,
    "एक": 1,
    "दो": 2,
    "तीन": 3,
    "चार": 4,
    "पांच": 5,
    "पाँच": 5,
    "छह": 6,
    "छः": 6,
    "सात": 7,
    "आठ": 8,
    "नौ": 9,
    "दस": 10,
    "ग्यारह": 11,
    "बारह": 12,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
}
MORNING = ("subah", "subha", "सुबह", "morning", "am", "a m")
NOON = ("dopahar", "dopehar", "dupahar", "दोपहर", "afternoon", "noon")
CLOCK_CONTEXT = (
    "baje",
    "bje",
    "बजे",
    "o clock",
    "oclock",
    "saade",
    "sade",
    "साढ़े",
    "साढे",
    "sava",
    "sawa",
    "सवा",
    "paune",
    "पौने",
    "half past",
    "quarter past",
    "quarter to",
)
EVENING = ("shaam", "sham", "शाम", "evening", "pm", "p m", "raat", "रात", "night")


@dataclass(frozen=True)
class DateResult:
    date: dt.date | None
    ambiguous: bool = False
    candidates: tuple[dt.date, ...] = field(default_factory=tuple)
    reason: str = ""


def _has(s: str, words: tuple[str, ...]) -> bool:
    padded = f" {s} "
    return any(f" {w} " in padded for w in words)


def resolve_date(text: str, today: dt.date) -> DateResult | None:
    """Return the date the caller means, or ``None`` if the text names no date.

    Booking context: "kal" means tomorrow (callers book future slots).
    """
    s = normalise(text)

    iso = re.search(r"\b(\d{4}) (\d{1,2}) (\d{1,2})\b", s.replace("-", " "))
    if iso:
        try:
            return DateResult(dt.date(int(iso[1]), int(iso[2]), int(iso[3])))
        except ValueError:
            return DateResult(None, reason="invalid_date")

    if _has(s, DAY_AFTER):
        return DateResult(today + dt.timedelta(days=2))
    if _has(s, ("narson", "नरसों")):
        return DateResult(today + dt.timedelta(days=3))

    explicit = _explicit_day_month(s, today)
    if explicit is not None:
        return explicit

    days = [WEEKDAYS[t] for t in s.split() if t in WEEKDAYS]
    # "shukravar nahi, shanivar ko" / "not Friday, Saturday": the last day named wins.
    negated = _has(s, ("nahi", "nahin", "नहीं", "not", "no", "instead", "balki", "बल्कि"))
    wd = (days[-1] if negated else days[0]) if days else None
    if wd is not None:
        ahead = (wd - today.weekday()) % 7
        upcoming = today + dt.timedelta(days=ahead or 7)
        if _has(s, NEXT_WORDS):
            this_monday = today - dt.timedelta(days=today.weekday())
            next_week_day = this_monday + dt.timedelta(days=7 + wd)
            if next_week_day != upcoming:
                # "Next Friday" said on Monday: this week's Friday or next week's? Ask.
                return DateResult(
                    None,
                    ambiguous=True,
                    candidates=(upcoming, next_week_day),
                    reason="next_weekday",
                )
            return DateResult(next_week_day)
        if ahead == 0 and _has(s, TODAY_WORDS + THIS_WORDS):
            return DateResult(today)
        return DateResult(upcoming)

    if _has(s, TOMORROW_WORDS):
        return DateResult(today + dt.timedelta(days=1))
    if _has(s, TODAY_WORDS):
        return DateResult(today)
    if _has(s, NEXT_WEEK):
        return DateResult(None, ambiguous=True, reason="week_without_day")
    return None


def _explicit_day_month(s: str, today: dt.date) -> DateResult | None:
    # "25 december", "25th dec", "december 25", "25 तारीख", "25 tarikh", "25 / 12"
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)? (?:of )?([a-z\u0900-\u097f]+)", s)
    month = None
    day = None
    if m and m[2] in MONTHS:
        day, month = int(m[1]), MONTHS[m[2]]
    else:
        m2 = re.search(r"\b([a-z]+) (\d{1,2})(?:st|nd|rd|th)?\b", s)
        if m2 and m2[1] in MONTHS:
            day, month = int(m2[2]), MONTHS[m2[1]]
    if day is None:
        m3 = re.search(r"\b(\d{1,2}) / (\d{1,2})\b", s)
        if m3:
            day, month = int(m3[1]), int(m3[2])
    if day is None:
        m4 = re.search(
            r"\b(\d{1,2})(?:st|nd|rd|th)? (?:tarikh|tareekh|tareek|तारीख|तारीख़|date)\b", s
        )
        if m4:
            day = int(m4[1])
    if day is None:
        return None
    if month is None:
        candidate = _safe_date(today.year, today.month, day)
        if candidate is None or candidate < today:
            ny, nm = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
            candidate = _safe_date(ny, nm, day)
        return DateResult(candidate, reason="" if candidate else "invalid_date")
    candidate = _safe_date(today.year, month, day)
    if candidate is not None and candidate < today:
        candidate = _safe_date(today.year + 1, month, day)
    return DateResult(candidate, reason="" if candidate else "invalid_date")


def _safe_date(y: int, m: int, d: int) -> dt.date | None:
    try:
        return dt.date(y, m, d)
    except ValueError:
        return None


@dataclass(frozen=True)
class TimeResult:
    """Candidate clock times, most likely first (e.g. "5 baje" -> 17:00 then 05:00)."""

    candidates: tuple[dt.time, ...]
    period_given: bool


def resolve_time(text: str) -> TimeResult | None:
    s = normalise(text)
    period: str | None = None
    if _has(s, MORNING):
        period = "am"
    elif _has(s, NOON):
        period = "noon"
    elif _has(s, EVENING):
        period = "pm"

    hour: int | None = None
    minute = 0
    m = re.search(r"\b(\d{1,2}):(\d{2})\b", s)
    if m:
        hour, minute = int(m[1]), int(m[2])
    else:
        m = re.search(r"\b(\d{1,2}) ?(?:baje|bje|बजे|o clock|oclock|am|pm|a m|p m)\b", s)
        if m is None:
            m = re.search(r"\b(?:at|around|ko|को|lagbhag) (\d{1,2})\b", s)
        if m is None and period is not None:
            hour = _bare_hour(s)
        if m:
            hour = int(m[1])
        elif hour is None and (period is not None or _has(s, CLOCK_CONTEXT)):
            # Number words ("das", "पाँच") only count next to a time cue, so "kar do" is not 2.
            hour = _hour_from_words(s)
        if hour is not None:
            if _has(s, ("saade", "sade", "साढ़े", "साढे", "half past")):
                minute = 30
            elif _has(s, ("sava", "sawa", "सवा", "quarter past")):
                minute = 15
            elif _has(s, ("paune", "पौने", "quarter to")):
                hour, minute = (hour - 1) % 12 or 12, 45
            elif minute == 0:  # English "five thirty", "ten fifteen", "four forty five"
                for words, mins in ((("thirty",), 30), (("fifteen",), 15), (("forty five",), 45)):
                    if _has(s, words):
                        minute = mins
                        break
        elif _has(s, ("dedh", "डेढ़", "डेढ")) and _has(s, CLOCK_CONTEXT + EVENING + NOON):
            hour, minute = 1, 30
        elif _has(s, ("dhai", "dhaai", "ढाई")) and _has(s, CLOCK_CONTEXT + EVENING + NOON):
            hour, minute = 2, 30
    if hour is None or not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None

    if hour > 12 or hour == 0:
        return TimeResult((dt.time(hour, minute),), True)
    am = dt.time(hour % 12, minute)
    pm = dt.time(hour % 12 + 12, minute)
    if period == "am":
        return TimeResult((am,), True)
    if period == "pm":
        return TimeResult((pm,), True)
    if period == "noon":
        return TimeResult((pm if hour < 12 else dt.time(12, minute),), True)
    # No period: clinics run roughly 9-21, so 1-7 is most likely afternoon/evening.
    if hour == 12:
        return TimeResult((dt.time(12, minute),), False)
    return TimeResult((pm, am) if hour <= 7 else (am, pm), False)


def _bare_hour(s: str) -> int | None:
    """A bare number next to a period word ("shaam 5"), skipping day-of-month numbers."""
    toks = s.split()
    for i, tok in enumerate(toks):
        if tok.isdigit() and 1 <= int(tok) <= 12:
            nxt = toks[i + 1] if i + 1 < len(toks) else ""
            if nxt in MONTHS or nxt in ("tarikh", "tareekh", "तारीख", "date", "/"):
                continue
            return int(tok)
    return None


def _hour_from_words(s: str) -> int | None:
    for tok in s.split():
        if tok in HOUR_WORDS:
            return HOUR_WORDS[tok]
    return None
