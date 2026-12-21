"""English words that the Hindi speech model writes in Devanagari, mapped back to English.

IndicConformer decodes every call as Hindi, so "heart specialist at eleven" arrives as
"हार्ट स्पेशलिस्ट एट इलेवन". The rule-based NLU only knows those words in Latin script, so before
this map such turns were not understood at all (laptop voice test, 2026-12-22). Only closed
vocabulary is mapped: numbers, days, times of day, yes/no and booking words. Names stay as heard.
"""

from __future__ import annotations

import unicodedata

_WORDS: dict[str, tuple[str, ...]] = {
    "zero": ("जीरो", "ज़ीरो"),
    "one": ("वन",),
    "two": ("टू",),
    "three": ("थ्री",),
    "four": ("फोर", "फ़ोर", "फॉर"),
    "five": ("फाइव", "फाईव", "फ़ाइव", "फाव"),
    "six": ("सिक्स",),
    "seven": ("सेवन",),
    "nine": ("नाइन", "नाईन"),
    "ten": ("टेन",),
    "eleven": ("इलेवन", "इलेवेन"),
    "twelve": ("ट्वेल्व", "ट्वेल्भ"),
    "thirty": ("थर्टी",),
    "fifteen": ("फिफ्टीन",),
    "forty": ("फोर्टी", "फ़ोर्टी"),
    "double": ("डबल",),
    "morning": ("मॉर्निंग", "मार्निंग", "मोर्निंग"),
    "afternoon": ("आफ्टरनून", "आफ़्टरनून"),
    "noon": ("नून",),
    "evening": ("इवनिंग", "ईवनिंग"),
    "night": ("नाइट",),
    "today": ("टुडे",),
    "tomorrow": ("टुमॉरो", "टुमारो", "टुमोरो"),
    "next": ("नेक्स्ट",),
    "week": ("वीक",),
    "monday": ("मंडे", "मन्डे"),
    "tuesday": ("ट्यूज़डे", "ट्यूजडे", "ट्यूसडे"),
    "wednesday": ("वेडनेसडे", "वेनसडे", "वेन्सडे", "वेडनसडे"),
    "thursday": ("थर्सडे", "थर्सडेे", "थर्जडे", "थर्ज़डे"),
    "friday": ("फ्राइडे", "फ्रायडे"),
    "saturday": ("सैटरडे", "सटरडे", "सेटरडे"),
    "sunday": ("संडे",),
    "yes": ("यस", "येस"),
    "no": ("नो",),
    "okay": ("ओके",),
    "correct": ("करेक्ट",),
    "wrong": ("रॉन्ग", "रोंग"),
    "please": ("प्लीज", "प्लीज़"),
    "thank": ("थैंक", "थैंक्स"),
    "you": ("यू",),
    "my": ("माय",),
    "name": ("नेम",),
    "is": ("इज", "इज़"),
    "patient": ("पेशेंट", "पेशंट"),
    "patients": ("पेशेंट्स",),
    "i": ("आई",),
    "want": ("वांट", "वॉन्ट", "वान्ट"),
    "need": ("नीड",),
    "like": ("लाइक",),
    "would": ("वुड",),
    "see": ("सी",),
    "can": ("कैन",),
    "the": ("द",),
    "with": ("विद",),
    "on": ("ऑन",),
    "in": ("इन",),
    "an": ("एन",),
    "hello": ("हेलो", "हैलो"),
    "book": ("बुक",),
    "appointment": ("अपॉइंटमेंट", "अपॉइंटमेन्ट", "अपोइंटमेंट"),
    "doctor": ("डॉक्टर", "डॉ", "डाक्टर"),
    "specialist": ("स्पेशलिस्ट", "स्पेशलिश्ट"),
    "heart": ("हार्ट",),
    "skin": ("स्किन", "स्कीन", "स्कीिन"),
    "child": ("चाइल्ड", "चाल्ड"),
    "children": ("चिल्ड्रन",),
    "bone": ("बोन",),
    "orthopedic": ("ऑर्थोपेडिक", "आर्थोपेडिक"),
    "general": ("जनरल",),
    "physician": ("फिजिशियन", "फ़िज़िशियन"),
    "cancel": ("कैंसल", "कैंसिल"),
    "change": ("चेंज",),
}
_MAP = {unicodedata.normalize("NFC", dev): en for en, devs in _WORDS.items() for dev in devs}
_DIGITS = {"zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"}
# "एट" is "eight" inside a run of digits and "at" anywhere else ("एट इलेवन" = at eleven).
_EIGHT_OR_AT = "एट"
# Hindi number words the speech model spells in more than one way.
_HINDI_VARIANTS = {"पांँच": "पाँच", "पाच": "पाँच", "पान्च": "पाँच", "छे": "छह"}
# Hindi words that keep a sentence Hindi even when most words are English.
_KEEP_HINDI = frozenset(("में", "को", "का", "की", "के", "है", "बजे", "चाहिए", "मुझे", "मेरा", "मेरी"))


def to_latin(text: str) -> tuple[str, float]:
    """Map known English words back to English; returns the text and the share of words mapped."""
    words = unicodedata.normalize("NFC", text).split()
    out: list[str] = []
    mapped = 0
    for w in words:
        core = w.strip("।.,?!")
        core = _HINDI_VARIANTS.get(core, core)
        if core == _EIGHT_OR_AT:
            prev = out[-1].strip("।.,?!") if out else ""
            out.append("eight" if prev in _DIGITS or prev == "eight" else "at")
            mapped += 1
        elif core in _MAP:
            out.append(_MAP[core])
            mapped += 1
        else:
            out.append(core if core != w.strip() else w)
    return " ".join(out), (mapped / len(words) if words else 0.0)


def is_english_sentence(text: str, share: float) -> bool:
    """Mostly English words and no Hindi grammar words: the caller is speaking English."""
    words = set(unicodedata.normalize("NFC", text).split())
    return share >= 0.6 and not (words & _KEEP_HINDI)
