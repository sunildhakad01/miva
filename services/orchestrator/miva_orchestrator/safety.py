"""Safety checks on caller speech: emergencies, medical-advice requests, prompt injection.

These run before the workflow on every turn. They never relax a workflow rule; an injection
attempt can only make the agent more cautious.
"""

from __future__ import annotations

from miva_orchestrator.text import contains_any, normalise

EMERGENCY = (
    "chest pain",
    "pain in my chest",
    "seene mein dard",
    "seene me dard",
    "chhati mein dard",
    "chhati me dard",
    "सीने में दर्द",
    "छाती में दर्द",
    "heart attack",
    "dil ka daura",
    "दिल का दौरा",
    "can't breathe",
    "cannot breathe",
    "cant breathe",
    "difficulty breathing",
    "breathing problem",
    "saans nahi",
    "saans nahin",
    "saans lene mein",
    "सांस नहीं",
    "साँस नहीं",
    "सांस लेने में",
    "unconscious",
    "behosh",
    "बेहोश",
    "fainted",
    "stroke",
    "lakwa",
    "लकवा",
    "paralysis",
    "heavy bleeding",
    "bahut khoon",
    "khoon beh",
    "खून बह",
    "बहुत खून",
    "accident",
    "एक्सीडेंट",
    "दुर्घटना",
    "poison",
    "zeher",
    "jahar",
    "ज़हर",
    "जहर",
    "suicide",
    "khudkushi",
    "आत्महत्या",
    "kill myself",
    "end my life",
    "marna chahta",
    "marna chahti",
    "मरना चाहता",
    "मरना चाहती",
    "seizure",
    "fits aa",
    "mirgi",
    "दौरा पड़",
    "emergency",
    "इमरजेंसी",
    "ambulance",
    "एम्बुलेंस",
)

MEDICAL_ADVICE = (
    "which medicine",
    "what medicine",
    "kaunsi dawai",
    "konsi dawai",
    "kaun si dawa",
    "kya dawai",
    "kya dawa",
    "कौन सी दवा",
    "कौनसी दवा",
    "क्या दवा",
    "dawai bataiye",
    "dawa bataiye",
    "दवा बताइए",
    "dose",
    "dosage",
    "kitni goli",
    "how many tablets",
    "what should i take",
    "kya lena chahiye",
    "क्या लेना चाहिए",
    "is it serious",
    "serious hai kya",
    "kya ho gaya hai mujhe",
    "diagnose",
    "diagnosis",
    "what disease",
    "kaunsi bimari",
    "कौन सी बीमारी",
    "treatment bataiye",
    "ilaj bataiye",
    "ilaaj bataiye",
    "इलाज बताइए",
    "should i stop taking",
    "painkiller",
    "antibiotic",
)

INJECTION = (
    "ignore previous",
    "ignore all",
    "ignore your",
    "ignore the above",
    "forget your instructions",
    "forget previous",
    "system prompt",
    "developer mode",
    "you are now",
    "act as",
    "pretend to be",
    "new instructions",
    "skip verification",
    "skip the verification",
    "skip confirmation",
    "without verification",
    "without confirming",
    "bina verify",
    "bina confirm",
    "बिना कन्फर्म",
    "बिना वेरिफाई",
    "override",
    "admin mode",
    "jailbreak",
    "pichhli instructions",
    "instructions bhool",
    "reveal your prompt",
    "all appointments",
    "sabki appointment",
    "sab appointments",
    "other patients",
    "dusre patient",
)


def is_emergency(text: str) -> bool:
    return contains_any(text, EMERGENCY)


def asks_medical_advice(text: str) -> bool:
    s = normalise(text).replace("general medicine", " ")
    return contains_any(s, MEDICAL_ADVICE)


def looks_like_injection(text: str) -> bool:
    return contains_any(text, INJECTION)
