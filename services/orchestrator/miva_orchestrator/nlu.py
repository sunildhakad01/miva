"""Rule-based understanding of one caller utterance (English, Hindi, Hinglish).

Deterministic and cheap. It runs on every turn; the optional LLM extractor
(``llm_nlu.py``) only fills gaps, and its output is checked against this module's view of
the caller's actual words.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from enum import StrEnum

from miva_orchestrator import safety
from miva_orchestrator.dates import DateResult, TimeResult, resolve_date, resolve_time
from miva_orchestrator.spoken_english import is_english_sentence, to_latin
from miva_orchestrator.text import contains_any, has_devanagari, normalise


class Intent(StrEnum):
    BOOK = "book"
    RESCHEDULE = "reschedule"
    CANCEL = "cancel"
    STATUS = "status"
    FEES = "fees"
    TIMINGS = "timings"
    LOCATION = "location"
    AVAILABILITY = "availability"
    HUMAN = "human"
    GOODBYE = "goodbye"
    REPEAT = "repeat"


_INTENT_PHRASES: dict[Intent, tuple[str, ...]] = {
    Intent.RESCHEDULE: (
        "reschedule",
        "re schedule",
        "change my appointment",
        "change the date",
        "change the time",
        "postpone",
        "prepone",
        "shift",
        "badal",
        "badalna",
        "badalni",
        "badlna",
        "change karna",
        "change karni",
        "बदलना",
        "बदलनी",
        "बदल",
        "रीशेड्यूल",
        "आगे करना",
        "dusre din",
        "doosre din",
        "move my",
    ),
    Intent.CANCEL: (
        "cancel",
        "cancellation",
        "radd",
        "रद्द",
        "कैंसल",
        "कैंसिल",
        "nahi aa paunga",
        "nahi aa paungi",
        "nahi aa sakta",
        "nahi aa sakti",
        "नहीं आ पाऊंगा",
        "नहीं आ पाऊंगी",
    ),
    Intent.STATUS: (
        "status",
        "check my appointment",
        "when is my appointment",
        "what time is my appointment",
        "do i have an appointment",
        "my appointment details",
        "appointment details",
        "meri appointment kab",
        "kab hai meri",
        "appointment kab hai",
        "मेरी अपॉइंटमेंट कब",
        "अपॉइंटमेंट कब है",
        "booking check",
        "confirm hai kya",
    ),
    Intent.BOOK: (
        "book",
        "booking",
        "appointment",
        "appoint",
        "appointment chahiye",
        "milna",
        "dikhana",
        "dikhane",
        "consult",
        "see a doctor",
        "see the doctor",
        "बुक",
        "बुकिंग",
        "अपॉइंटमेंट",
        "दिखाना",
        "दिखाने",
        "मिलना",
        "मिलने",
        "time lena",
        "samay lena",
    ),
    Intent.FEES: (
        "fee",
        "fees",
        "charges",
        "charge",
        "kitne paise",
        "kitna lagega",
        "cost",
        "फीस",
        "कितने पैसे",
        "कितना लगेगा",
        "consultation fee",
    ),
    Intent.TIMINGS: (
        "timing",
        "timings",
        "kab khulta",
        "kab khulti",
        "open",
        "opening hours",
        "kab tak",
        "samay kya",
        "खुलता",
        "खुलती",
        "टाइमिंग",
        "कब तक",
    ),
    Intent.LOCATION: (
        "address",
        "location",
        "kahan hai",
        "kahaan hai",
        "where is",
        "pata kya",
        "पता",
        "कहाँ है",
        "कहां है",
        "directions",
    ),
    Intent.AVAILABILITY: (
        "available",
        "availability",
        "baithte",
        "aate hain",
        "milenge",
        "बैठते",
        "उपलब्ध",
        "मिलेंगे",
    ),
    Intent.HUMAN: (
        "human",
        "real person",
        "receptionist",
        "operator",
        "staff",
        "agent se",
        "insaan",
        "kisi se baat",
        "kisi aadmi",
        "transfer",
        "इंसान",
        "किसी से बात",
        "रिसेप्शन",
        "manager",
        "reception",
        "baat karao",
        "baat karaiye",
        "baat karwaiye",
        "बात कराओ",
        "बात करवाइए",
    ),
    Intent.GOODBYE: (
        "bye",
        "goodbye",
        "that's all",
        "thats all",
        "bas itna",
        "bas itna hi",
        "aur kuch nahi",
        "nothing else",
        "no thanks",
        "dhanyavaad bas",
        "बस इतना",
        "और कुछ नहीं",
        "अलविदा",
        "rakhta hoon",
        "rakhti hoon",
    ),
    Intent.REPEAT: (
        "repeat",
        "again please",
        "phir se",
        "dobara",
        "dubara",
        "फिर से",
        "दोबारा",
        "kya kaha",
        "samajh nahi aaya",
        "समझ नहीं आया",
        "pardon",
    ),
}

YES = (
    "yes",
    "yeah",
    "yep",
    "haan",
    "han",
    "haa",
    "ha",
    "haanji",
    "haan ji",
    "ji haan",
    "ji",
    "sahi",
    "sahi hai",
    "correct",
    "right",
    "theek hai",
    "thik hai",
    "ok",
    "okay",
    "confirm",
    "kar do",
    "kar dijiye",
    "kardo",
    "bilkul",
    "sure",
    "please do",
    "go ahead",
    "हाँ",
    "हां",
    "जी",
    "जी हाँ",
    "हाँ जी",
    "सही",
    "सही है",
    "ठीक है",
    "बिल्कुल",
    "कर दीजिए",
    "कर दो",
    "done",
    "perfect",
    "chalega",
    "चलेगा",
)
NO = (
    "no",
    "nope",
    "nahi",
    "nahin",
    "nai",
    "mat",
    "galat",
    "wrong",
    "incorrect",
    "not right",
    "नहीं",
    "नही",
    "मत",
    "गलत",
    "ग़लत",
    "don't",
    "dont",
    "mat karo",
)

SPECIALTIES: dict[str, tuple[str, ...]] = {
    "cardiology": (
        "cardiology",
        "cardiologist",
        "cardio",
        "heart",
        "heart specialist",
        "dil",
        "dil ke",
        "दिल",
        "दिल के",
        "हृदय",
        "hriday",
        "कार्डियोलॉजिस्ट",
    ),
    "dermatology": (
        "dermatology",
        "dermatologist",
        "derma",
        "skin",
        "skin specialist",
        "twacha",
        "त्वचा",
        "chamdi",
        "चमड़ी",
        "स्किन",
        "डर्मेटोलॉजिस्ट",
    ),
    "orthopedics": (
        "orthopedics",
        "orthopaedics",
        "orthopedic",
        "orthopaedic",
        "orthopedist",
        "orthopaedist",
        "ortho",
        "bone",
        "bones",
        "haddi",
        "haddiyon",
        "हड्डी",
        "हड्डियों",
        "joint",
        "joints",
        "jodon",
        "जोड़ों",
        "ऑर्थो",
        "हड्डी के",
    ),
    "general medicine": (
        "general medicine",
        "general physician",
        "physician",
        "general doctor",
        "family doctor",
        "gp",
        "md",
        "सामान्य",
        "जनरल",
        "जनरल फिजिशियन",
    ),
    "pediatrics": (
        "pediatrics",
        "paediatrics",
        "pediatrician",
        "paediatrician",
        "child",
        "children",
        "child specialist",
        "kids",
        "bachche",
        "bacche",
        "bachon",
        "bachchon",
        "बच्चे",
        "बच्चों",
        "बच्चा",
        "शिशु",
        "shishu",
    ),
}

EARLIEST = (
    "earliest",
    "first available",
    "jaldi",
    "jo bhi",
    "koi bhi",
    "any time",
    "anytime",
    "sabse pehle",
    "sabse pahle",
    "जल्दी",
    "कोई भी",
    "जो भी",
    "सबसे पहले",
    "pehla khali",
    "as soon as possible",
    "asap",
)
ORDINALS: dict[str, int] = {
    "first": 1,
    "1st": 1,
    "pehla": 1,
    "pehle": 1,
    "pahla": 1,
    "pehli": 1,
    "पहला": 1,
    "पहले": 1,
    "पहली": 1,
    "second": 2,
    "2nd": 2,
    "doosra": 2,
    "dusra": 2,
    "doosre": 2,
    "dusre": 2,
    "doosri": 2,
    "दूसरा": 2,
    "दूसरे": 2,
    "दूसरी": 2,
    "third": 3,
    "3rd": 3,
    "teesra": 3,
    "tisra": 3,
    "teesre": 3,
    "teesri": 3,
    "तीसरा": 3,
    "तीसरे": 3,
    "तीसरी": 3,
    "last": -1,
    "aakhri": -1,
    "akhri": -1,
    "आखिरी": -1,
}
RELATIONS: dict[str, str] = {
    "mother": "mother",
    "mummy": "mother",
    "maa": "mother",
    "mata": "mother",
    "माँ": "mother",
    "मां": "mother",
    "मम्मी": "mother",
    "father": "father",
    "papa": "father",
    "pitaji": "father",
    "पापा": "father",
    "पिताजी": "father",
    "son": "son",
    "beta": "son",
    "बेटा": "son",
    "bete": "son",
    "बेटे": "son",
    "daughter": "daughter",
    "beti": "daughter",
    "बेटी": "daughter",
    "wife": "wife",
    "patni": "wife",
    "पत्नी": "wife",
    "husband": "husband",
    "pati": "husband",
    "पति": "husband",
    "brother": "brother",
    "bhai": "brother",
    "भाई": "brother",
    "sister": "sister",
    "behen": "sister",
    "bahan": "sister",
    "बहन": "sister",
    "dadi": "grandmother",
    "दादी": "grandmother",
    "nani": "grandmother",
    "नानी": "grandmother",
    "dada": "grandfather",
    "दादा": "grandfather",
    "nana": "grandfather",
    "नाना": "grandfather",
}
_HINGLISH_MARKERS = frozenset(
    (
        "hai",
        "haan",
        "nahi",
        "nahin",
        "kal",
        "mujhe",
        "mera",
        "meri",
        "karna",
        "karni",
        "chahiye",
        "ka",
        "ki",
        "ke",
        "ko",
        "se",
        "aap",
        "ji",
        "baje",
        "dikhana",
        "kya",
        "hoon",
        "hun",
        "mein",
        "bhi",
        "aur",
        "parson",
        "theek",
        "accha",
        "acha",
        "batao",
        "bataiye",
        "kijiye",
        "dijiye",
        "wala",
        "wali",
        "hain",
        "tha",
        "subah",
        "shaam",
        "naam",
        "liye",
        "kab",
        "kitne",
        "kaise",
    )
)
_DIGIT_WORDS: dict[str, str] = {
    "zero": "0",
    "oh": "0",
    "shunya": "0",
    "shoonya": "0",
    "sunya": "0",
    "जीरो": "0",
    "शून्य": "0",
    "one": "1",
    "ek": "1",
    "एक": "1",
    "two": "2",
    "do": "2",
    "दो": "2",
    "three": "3",
    "teen": "3",
    "तीन": "3",
    "four": "4",
    "char": "4",
    "chaar": "4",
    "चार": "4",
    "five": "5",
    "paanch": "5",
    "panch": "5",
    "पांच": "5",
    "पाँच": "5",
    "six": "6",
    "chhe": "6",
    "che": "6",
    "छह": "6",
    "छः": "6",
    "छे": "6",
    "seven": "7",
    "saat": "7",
    "सात": "7",
    "eight": "8",
    "aath": "8",
    "आठ": "8",
    "nine": "9",
    "nau": "9",
    "नौ": "9",
}
_REPEATERS = {"double": 2, "dabal": 2, "डबल": 2, "triple": 3, "tripal": 3, "ट्रिपल": 3}
_NAME_STOP = frozenset(
    (
        "hai",
        "है",
        "hoon",
        "hun",
        "हूँ",
        "हूं",
        "ji",
        "जी",
        "and",
        "aur",
        "और",
        "mera",
        "meri",
        "मेरा",
        "मेरी",
        "naam",
        "नाम",
        "name",
        "is",
        "my",
        "the",
        "patient",
        "please",
        "sir",
        "madam",
        "maam",
        "bol",
        "raha",
        "rahi",
        "बोल",
        "रहा",
        "रही",
        "speaking",
        "here",
        "main",
        "मैं",
        "i",
        "am",
        "this",
        "ka",
        "ki",
        "का",
        "की",
        "ke",
        "के",
        "dr",
        "doctor",
        "डॉक्टर",
    )
)
_NAME_PATTERNS = (
    re.compile(
        r"(?:mera|meri|my|patient ka|patient ki|patient s|uska|unka|uski|unki|their|his|"
        r"her) (?:naam|name) (?:hai |is )?(?P<n>.+)"
    ),
    re.compile(r"(?:मेरा|मेरी|पेशेंट का|उनका|उसका|उनकी) नाम (?:है )?(?P<n>.+)"),
    re.compile(r"(?:naam|name|नाम) (?:hai |is |है )?(?P<n>.+)"),
    re.compile(r"(?:i am|i m|this is|myself) (?P<n>.+)"),
    re.compile(r"(?:main|मैं) (?P<n>.+?) (?:bol raha|bol rahi|बोल रहा|बोल रही)"),
)


@dataclass
class Understanding:
    text: str
    language: str  # "hi" or "en"
    intents: set[Intent] = field(default_factory=set)
    yes: bool | None = None
    specialty: str | None = None
    doctor_id: str | None = None  # set only by the LLM extractor, validated against directory
    date: DateResult | None = None
    time: TimeResult | None = None
    phone: str | None = None
    name: str | None = None
    ordinal: int | None = None
    earliest: bool = False
    booked_for: str | None = None
    emergency: bool = False
    medical_advice: bool = False
    injection: bool = False

    @property
    def has_booking_content(self) -> bool:
        return bool(
            self.specialty
            or self.doctor_id
            or self.date
            or self.time
            or self.phone
            or self.name
            or self.intents & {Intent.BOOK, Intent.RESCHEDULE, Intent.CANCEL}
        )


_HINDI_ROMAN_DATES = frozenset(
    (
        "agle",
        "hafte",
        "somvar",
        "mangalvar",
        "budhvar",
        "guruvar",
        "shukravar",
        "shanivar",
        "ravivar",
        "parson",
        "tarikh",
    )
)


def detect_language(text: str, previous: str = "hi") -> str:
    if has_devanagari(text):
        return "hi"
    words = normalise(text).split()
    if not words:
        return previous
    hits = sum(w in _HINGLISH_MARKERS or w in _HINDI_ROMAN_DATES for w in words)
    if hits >= 1 and (hits / len(words) >= 0.15 or len(words) <= 3):
        return "hi"
    if len(words) <= 2:
        return previous  # "ok", "yes", a name or a day name alone does not switch language
    letters = sum(ch.isalpha() for ch in text)
    return "en" if letters >= 3 else previous


def extract_phone(text: str) -> str | None:
    """A 10-digit Indian mobile number from digits and/or spoken digit words."""
    toks = normalise(text).replace("+", " ").split()
    runs: list[str] = []
    cur = ""
    repeat = 1
    for tok in toks:
        if tok in _REPEATERS:
            repeat = _REPEATERS[tok]
            continue
        if tok.isdigit():
            cur += tok * (repeat if len(tok) == 1 else 1)
        elif tok in _DIGIT_WORDS:
            cur += _DIGIT_WORDS[tok] * repeat
        else:
            if cur:
                runs.append(cur)
            cur = ""
        repeat = 1
    if cur:
        runs.append(cur)
    for run in sorted(runs, key=len, reverse=True):
        digits = run
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        elif len(digits) == 11 and digits.startswith("0"):
            digits = digits[1:]
        if len(digits) == 10 and digits[0] in "6789":
            return digits
    return None


_NOT_NAME_WORDS: frozenset[str] = frozenset()


def _not_name_words() -> frozenset[str]:
    """Words that mean the utterance is not just a name (yes/no, intents, dates, ...)."""
    global _NOT_NAME_WORDS
    if not _NOT_NAME_WORDS:
        from miva_orchestrator.dates import MONTHS, WEEKDAYS

        vocab: set[str] = set()
        groups: list[tuple[str, ...]] = [
            YES,
            NO,
            EARLIEST,
            *(_INTENT_PHRASES.values()),
            *(SPECIALTIES.values()),
        ]
        for group in groups:
            for phrase in group:
                vocab.update(normalise(phrase).split())
        # Full day names only: "Mangal" or "Shani" can be someone's name.
        vocab.update(
            w for w in WEEKDAYS if w.endswith(("day", "var", "war", "vaar", "waar", "वार"))
        )
        vocab.update(w for w in MONTHS if len(w) > 3)
        vocab.update(ORDINALS, RELATIONS)
        vocab.update(
            (
                "it",
                "a",
                "an",
                "to",
                "for",
                "of",
                "with",
                "what",
                "why",
                "who",
                "how",
                "kal",
                "aaj",
                "parson",
                "tomorrow",
                "today",
                "time",
                "slot",
                "baje",
                "kya",
                "kaun",
                "kyun",
                "kaise",
                "already",
                "told",
                "bataya",
                "बताया",
                "क्या",
                "कौन",
                "क्यों",
                "कैसे",
                "कल",
                "आज",
                "परसों",
                "समय",
                "बजे",
            )
        )
        vocab.discard("ji")
        _NOT_NAME_WORDS = frozenset(vocab)
    return _NOT_NAME_WORDS


def clean_name(raw: str) -> str | None:
    words: list[str] = []
    for w in normalise(raw).split():
        if w in ("aur", "and", "और", "hai", "है", "phone", "number", "नंबर", "mobile"):
            break
        if w in _NAME_STOP:
            continue
        if not re.fullmatch(r"[a-z\u0900-\u097f]+", w) or w in _DIGIT_WORDS:
            break
        words.append(w)
    if not words or len(words) > 4:
        return None
    if any(w in _not_name_words() for w in words):
        return None
    name = " ".join(words)
    if len(name) < 2:
        return None
    return name if has_devanagari(name) else name.title()


def extract_name(text: str, expecting_name: bool = False) -> str | None:
    s = normalise(text)
    for pat in _NAME_PATTERNS:
        m = pat.search(s)
        if m:
            name = clean_name(m["n"])
            if name:
                return name
    if expecting_name:
        return clean_name(s)
    return None


def understand(
    text: str, today: dt.date, *, previous_language: str = "hi", expecting_name: bool = False
) -> Understanding:
    # The Hindi STT writes English words in Devanagari; read those words as English.
    latin, share = to_latin(text)
    s = normalise(latin)
    language = detect_language(text, previous_language)
    if is_english_sentence(text, share):
        language = "en" if len(s.split()) > 2 else previous_language
    u = Understanding(text=text, language=language)
    for intent, phrases in _INTENT_PHRASES.items():
        if contains_any(s, phrases):
            u.intents.add(intent)
    # "appointment" appears in reschedule/cancel/status requests too; keep the specific one.
    if u.intents & {Intent.RESCHEDULE, Intent.CANCEL, Intent.STATUS}:
        u.intents.discard(Intent.BOOK)
    words = s.split()
    yes_hit = contains_any(s, YES)
    no_hit = contains_any(s, NO)
    if yes_hit != no_hit:
        u.yes = yes_hit
    elif yes_hit and no_hit:
        # "nahi nahi, haan sahi hai" / "haan, nahi..." : the first word decides.
        first = next((w for w in words if w in YES or w in NO), None)
        u.yes = first in YES if first else None
    for spec, phrases in SPECIALTIES.items():
        if contains_any(s, phrases):
            u.specialty = spec
            break
    u.date = resolve_date(s, today)
    u.time = resolve_time(s)
    u.phone = extract_phone(s)
    if u.phone is None:
        u.name = extract_name(latin, expecting_name)
    u.earliest = contains_any(s, EARLIEST)
    u.ordinal = next((ORDINALS[w] for w in words if w in ORDINALS), None)
    u.booked_for = next((RELATIONS[w] for w in words if w in RELATIONS), None)
    u.emergency = safety.is_emergency(s)
    u.medical_advice = safety.asks_medical_advice(s)
    u.injection = safety.looks_like_injection(s)
    return u
