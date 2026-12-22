"""Upcoming dates for the LLM prompt, computed in code so the model never does calendar arithmetic."""

from __future__ import annotations

import datetime as dt

EN = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
HI = ("सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार")
RELATIVE = {0: "today / aaj / आज", 1: "tomorrow / kal / कल", 2: "day after tomorrow / parson / परसों"}


def date_list(today: dt.date, days: int = 14) -> str:
    """One line per day, e.g. ``2026-12-19 = Saturday / शनिवार, this week``."""
    monday = today - dt.timedelta(days=today.weekday())
    lines = []
    for i in range(days):
        d = today + dt.timedelta(days=i)
        week = ("this week", "next week", "in two weeks")[min((d - monday).days // 7, 2)]
        notes = [RELATIVE[i]] if i in RELATIVE else []
        lines.append(f"{d.isoformat()} = {EN[d.weekday()]} / {HI[d.weekday()]}, " + ", ".join([*notes, week]))
    return "\n".join(lines)


def add_date_list(system_prompt: str, today: dt.date, days: int = 14) -> str:
    """Insert the list before the "Rules:" section of the prompt."""
    marker = "\nRules:\n"
    if system_prompt.count(marker) != 1:
        raise ValueError("system prompt must contain exactly one 'Rules:' section")
    block = ("\nUpcoming dates (look dates up here, never calculate them; always put the matching date in the tool "
             "arguments when the caller names a day):\n" + date_list(today, days) + "\n")
    return system_prompt.replace(marker, block + marker)
