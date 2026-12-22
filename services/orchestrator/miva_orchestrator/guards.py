"""Last-line checks on what the agent is about to say.

The workflow only reaches success templates after a confirmed backend response, but any
free-form text (for example LLM phrasing in later phases) also passes through here.
"""

from __future__ import annotations

from miva_orchestrator.text import contains_any

# Phrases that announce a completed transaction.
SUCCESS_CLAIMS = (
    "is booked",
    "been booked",
    "booking is confirmed",
    "appointment is confirmed",
    "has been cancelled",
    "is cancelled",
    "been rescheduled",
    "has been moved",
    "is moved",
    "is done",
    "all done",
    "successfully",
    "बुक हो गया",
    "बुक हो गई",
    "बुक कर दिया",
    "बुक कर दी",
    "कैंसल कर दी गई",
    "कैंसल हो गई",
    "कैंसल हो गया",
    "बदल दी गई",
    "बदल दिया",
    "हो गया है",
    "book ho gaya",
    "book ho gayi",
    "cancel ho gaya",
    "cancel ho gayi",
    "confirm ho gaya",
    "पुष्टि हो गई",
    "कन्फर्म हो गया",
)
AI_DISCLOSURE_MARKERS = ("ai", "a i", "एआई", "artificial intelligence", "एआई सहायक")


class UnconfirmedClaim(Exception):
    pass


def claims_success(text: str) -> bool:
    return contains_any(text, SUCCESS_CLAIMS)


def check_reply(text: str, *, backend_confirmed: bool) -> str:
    """Return ``text`` unchanged, or raise if it claims success the backend did not confirm."""
    if claims_success(text) and not backend_confirmed:
        raise UnconfirmedClaim(text)
    return text


def has_ai_disclosure(text: str) -> bool:
    return contains_any(text, AI_DISCLOSURE_MARKERS)
