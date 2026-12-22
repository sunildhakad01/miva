"""Outbound call gating: consent, DND, category and calling window.

Every outbound campaign call must pass ``check`` immediately before dialling. The defaults are
conservative placeholders; the exact TRAI (TCCCPR 2018 and later amendments) windows and
category rules must be confirmed by legal review before launch (research/REGULATORY_CHECKS.md).
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from enum import StrEnum
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


class Category(StrEnum):
    SERVICE = "service"  # e.g. appointment reminder for an existing booking
    TRANSACTIONAL = "transactional"
    PROMOTIONAL = "promotional"


@dataclass(frozen=True)
class Contact:
    phone: str
    consent_given_at: dt.datetime | None
    consent_purpose: str | None
    consent_revoked: bool = False
    on_dnd: bool | None = None  # None = not scrubbed yet
    dnd_checked_at: dt.datetime | None = None


@dataclass(frozen=True)
class CampaignPolicy:
    category: Category
    purpose: str
    sender_registered: bool  # header / CLI declared (DLT / A2P declaration)
    window_start: dt.time = dt.time(10, 0)
    window_end: dt.time = dt.time(19, 0)
    dnd_max_age: dt.timedelta = dt.timedelta(days=7)
    consent_max_age: dt.timedelta = dt.timedelta(days=365)


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


def check(contact: Contact, policy: CampaignPolicy, now: dt.datetime) -> Decision:
    local = now.astimezone(IST)
    if not policy.sender_registered:
        return Decision(False, "sender_not_registered")
    if not (policy.window_start <= local.time() < policy.window_end):
        return Decision(False, "outside_calling_window")
    if contact.consent_revoked:
        return Decision(False, "consent_revoked")
    if contact.consent_given_at is None or contact.consent_purpose != policy.purpose:
        return Decision(False, "no_consent_for_purpose")
    if now - contact.consent_given_at > policy.consent_max_age:
        return Decision(False, "consent_expired")
    if policy.category == Category.PROMOTIONAL:
        if contact.on_dnd is None or contact.dnd_checked_at is None:
            return Decision(False, "dnd_not_checked")
        if now - contact.dnd_checked_at > policy.dnd_max_age:
            return Decision(False, "dnd_check_stale")
        if contact.on_dnd:
            return Decision(False, "on_dnd")
    return Decision(True, "ok")
