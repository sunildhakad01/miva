"""Transcripts heard by IndicConformer in the laptop voice test (2026-12-22)."""

from __future__ import annotations

import datetime as dt

from miva_orchestrator.nlu import understand
from miva_orchestrator.spoken_english import to_latin

TODAY = dt.date(2026, 12, 22)  # Tuesday


def test_english_in_devanagari_is_understood_as_english() -> None:
    u = understand("हेलो आई वुड लाइक टू सी अ हार्ट स्पेशलिस्ट", TODAY, previous_language="en")
    assert u.specialty == "cardiology" and u.language == "en"
    u = understand("कैन आई सी अ चाल्ड स्पेशलिस्ट ऑ मंडे एट फाव थर्टी इन द इवनिंग", TODAY)
    assert u.specialty == "pediatrics"
    assert u.date is not None and u.date.date == dt.date(2026, 12, 28)
    assert u.time is not None and dt.time(17, 30) in u.time.candidates


def test_eight_versus_at() -> None:
    assert to_latin("नाइन एट नाइन एट")[0] == "nine eight nine eight"
    assert to_latin("एट इलेवन इन द मॉर्निंग")[0] == "at eleven in the morning"
    u = understand("एट इलेवन इन द मॉर्निंग", TODAY, previous_language="en")
    assert u.time is not None and u.time.candidates[0] == dt.time(11, 0)


def test_digits_and_names() -> None:
    u = understand("नाइन एट नाइन एट नाइन एट नाइन एट नाइन एट", TODAY, previous_language="en")
    assert u.phone == "9898989898"
    u = understand("नौ आठ सात छः पांँच चार तीन दो एक शून्य", TODAY)
    assert u.phone == "9876543210"
    u = understand("माय नेम इज राहुल मेहरा", TODAY, previous_language="en", expecting_name=True)
    assert u.name == "राहुल मेहरा"


def test_hinglish_stays_hindi() -> None:
    u = understand("मॉर्निंग में इलेवन बजे", TODAY)
    assert u.language == "hi" and u.time is not None and u.time.candidates[0] == dt.time(11, 0)
    u = understand("शाम को साढ़े पाच बजे", TODAY)
    assert u.time is not None and u.time.candidates[0] == dt.time(17, 30)


def test_hindi_words_are_not_changed() -> None:
    assert to_latin("इस हफ्ते मई में")[0] == "इस हफ्ते मई में"
