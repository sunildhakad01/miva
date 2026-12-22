"""Text normalisation and error rates for Hindi, English and Hinglish.

Pure Python so it runs anywhere and is unit-tested on CPU.
"""

from __future__ import annotations

import re
import unicodedata

# Devanagari danda/double danda, common ASCII and Unicode punctuation.
_PUNCT_RE = re.compile(r"[।॥.,!?;:\"'`()\[\]{}<>@#$%^&*_+=|\\/~\-–—…“”‘’]")
_SPACE_RE = re.compile(r"\s+")
_NUKTA = "़"


def normalize(text: str, strip_nukta: bool = False) -> str:
    """Normalise a transcript for scoring.

    NFC-normalises, lowercases Latin letters, removes punctuation (incl. ।),
    and collapses whitespace. ``strip_nukta`` gives a lenient score where
    ज़/ज, फ़/फ are treated as the same letter (speakers and annotators vary).
    """
    text = unicodedata.normalize("NFC", text or "")
    if strip_nukta:
        text = unicodedata.normalize("NFD", text).replace(_NUKTA, "")
        text = unicodedata.normalize("NFC", text)
    text = text.lower()
    text = _PUNCT_RE.sub(" ", text)
    return _SPACE_RE.sub(" ", text).strip()


def _edit_distance(ref: list, hyp: list) -> int:
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        cur = [i] + [0] * len(hyp)
        for j, h in enumerate(hyp, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h))
        prev = cur
    return prev[-1]


def error_counts(ref: str, hyp: str, strip_nukta: bool = False) -> dict:
    """Return word/char edit counts so corpus-level rates can be summed."""
    r, h = normalize(ref, strip_nukta), normalize(hyp, strip_nukta)
    rw, hw = r.split(), h.split()
    rc, hc = list(r.replace(" ", "")), list(h.replace(" ", ""))
    return {
        "word_errors": _edit_distance(rw, hw),
        "ref_words": len(rw),
        "char_errors": _edit_distance(rc, hc),
        "ref_chars": len(rc),
    }


def wer(ref: str, hyp: str, strip_nukta: bool = False) -> float:
    c = error_counts(ref, hyp, strip_nukta)
    return c["word_errors"] / max(c["ref_words"], 1)


def cer(ref: str, hyp: str, strip_nukta: bool = False) -> float:
    c = error_counts(ref, hyp, strip_nukta)
    return c["char_errors"] / max(c["ref_chars"], 1)


def corpus_rates(counts: list[dict]) -> dict:
    """Corpus WER/CER = total errors / total reference units (not a mean of ratios)."""
    we = sum(c["word_errors"] for c in counts)
    rw = sum(c["ref_words"] for c in counts)
    ce = sum(c["char_errors"] for c in counts)
    rc = sum(c["ref_chars"] for c in counts)
    return {"wer": we / max(rw, 1), "cer": ce / max(rc, 1), "utterances": len(counts)}
