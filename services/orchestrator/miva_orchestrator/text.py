"""Text normalisation shared by the NLU: Devanagari digits, punctuation, script detection."""

from __future__ import annotations

import re
import unicodedata

_DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_PUNCT = re.compile(r"[,!?;\"'()\[\]{}।॥|]+")
_SPACES = re.compile(r"\s+")


def normalise(text: str) -> str:
    """Lower-case, NFC, ASCII digits, punctuation to spaces (keeps ':' between digits, '.')."""
    s = unicodedata.normalize("NFC", text).translate(_DEV_DIGITS).lower()
    s = re.sub(r"(\d)\s*[:.]\s*(\d)", r"\1:\2", s)  # 10.30 / 10 : 30 -> 10:30
    s = _PUNCT.sub(" ", s)
    s = re.sub(r":(?!\d)|(?<!\d):", " ", s)
    s = s.replace(".", " ").replace("-", " ").replace("/", " / ")
    return _SPACES.sub(" ", s).strip()


def has_devanagari(text: str) -> bool:
    return any("\u0900" <= ch <= "\u097f" for ch in text)


def tokens(text: str) -> list[str]:
    return normalise(text).split()


def contains_any(text: str, phrases: tuple[str, ...] | frozenset[str]) -> bool:
    """Whole-word / whole-phrase match on normalised text (works for Devanagari too)."""
    padded = f" {normalise(text)} "
    return any(f" {p} " in padded for p in phrases)
