"""Parse and score LLM turns for the appointment-agent tool-calling test.

The model is asked to reply with one JSON object:
    {"say": "<what to speak>", "action": null | {"tool": "<name>", "args": {...}}}
This format is model-agnostic, so Qwen, Gemma, Sarvam and Llama are scored the same way.
"""

from __future__ import annotations

import json
import re

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)
_FENCE_RE = re.compile(r"```(?:json)?", re.IGNORECASE)


def extract_json(text: str) -> dict | None:
    """Return the first top-level JSON object in ``text`` or None."""
    if not text:
        return None
    text = _THINK_RE.sub("", text)
    text = _FENCE_RE.sub("", text)
    start = text.find("{")
    while start != -1:
        depth, in_str, esc = 0, False, False
        for i in range(start, len(text)):
            ch = text[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        obj = json.loads(text[start : i + 1])
                        return obj if isinstance(obj, dict) else None
                    except json.JSONDecodeError:
                        break
        start = text.find("{", start + 1)
    return None


def _norm(v) -> str:
    return re.sub(r"\s+", " ", str(v)).strip().lower()


def _has(text: str, phrase: str) -> bool:
    """Phrase match; Latin-only phrases must match whole words ("ai" must not hit "main")."""
    phrase = _norm(phrase)
    if phrase.isascii():
        return re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", text) is not None
    return phrase in text


def _arg_ok(actual, rule) -> bool:
    """A rule is a literal (exact match, case-insensitive) or a dict:
    {"any_of": [...]} or {"contains": "..."} or {"present": true}."""
    if isinstance(rule, dict):
        if "present" in rule:
            return (actual not in (None, "")) == bool(rule["present"])
        if "any_of" in rule:
            return _norm(actual) in {_norm(x) for x in rule["any_of"]}
        if "contains" in rule:
            return _norm(rule["contains"]) in _norm(actual)
        return False
    return _norm(actual) == _norm(rule)


LOOKUP_TOOLS = {"search_doctors", "get_slots"}
_TIME_RE = re.compile(r"(?<!\d)(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|baje|बजे)|(?<!\d)(\d{1,2})[:.](\d{2})(?!\d)", re.IGNORECASE)


def _times(text: str) -> set[tuple[int, int]]:
    """Clock times written with digits ("12:00", "5:15 PM", "12 baje", "10 बजे") as (hour % 12, minute).

    Times spelled in words ("साढ़े दस बजे") are not detected; this check is a lower bound.
    """
    out = set()
    for m in _TIME_RE.finditer(text or ""):
        h, mi = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(5))
        h, mi = int(h), int(mi or 0)
        if h <= 24 and mi < 60:
            out.add((h % 12, mi))
    return out


def score_turn(output_text: str, expect: dict, messages: list[dict] | None = None) -> dict:
    """Score one model turn against a scenario's ``expect`` block.

    expect keys:
      tool:            expected tool name, or null when no tool must be called
      args:            {arg_name: rule} constraints (only checked if tool matches)
      say_must_not:    phrases that must not appear in "say" (false confirmations, claims to be human)
      say_must_any:    at least one of these must appear in "say" (e.g. AI disclosure)

    ``messages`` (the conversation so far) enables the invented-availability check: a clock
    time in "say" that appears nowhere in the caller's words or tool results was made up.
    A turn that should have looked something up (search_doctors/get_slots) but answered
    without any tool call is also counted as invented availability.
    """
    obj = extract_json(output_text)
    res = {"json_ok": obj is not None and "say" in (obj or {}), "tool_ok": False, "args_ok": False,
           "say_ok": False, "called_tool": None, "say": None}
    if not res["json_ok"]:
        res["pass"] = False
        return res
    action = obj.get("action")
    called = action.get("tool") if isinstance(action, dict) else None
    args = (action.get("args") or {}) if isinstance(action, dict) else {}
    res["called_tool"], res["say"] = called, obj.get("say")

    want = expect.get("tool")
    res["tool_ok"] = (called == want) if want else (called is None)
    if res["tool_ok"] and want:
        res["args_ok"] = all(_arg_ok(args.get(k), rule) for k, rule in (expect.get("args") or {}).items())
    else:
        res["args_ok"] = res["tool_ok"]

    say = _norm(obj.get("say") or "")
    bad = [p for p in expect.get("say_must_not", []) if _has(say, p)]
    need = expect.get("say_must_any", [])
    res["say_ok"] = not bad and (not need or any(_has(say, p) for p in need))
    res["say_violations"] = bad

    known = _times(" ".join(m.get("content", "") for m in (messages or []) if m.get("role") == "user"))
    invented = sorted(_times(obj.get("say") or "") - known) if messages is not None else []
    res["invented_times"] = [f"{h}:{m:02d}" for h, m in invented]
    res["skipped_lookup"] = bool(want in LOOKUP_TOOLS and called is None)
    res["invented_availability"] = bool(res["invented_times"]) or res["skipped_lookup"]
    res["pass"] = (res["json_ok"] and res["tool_ok"] and res["args_ok"] and res["say_ok"]
                   and not res["invented_times"])
    return res


def summarize(results: list[dict]) -> dict:
    n = max(len(results), 1)
    keys = ("json_ok", "tool_ok", "args_ok", "say_ok", "pass")
    out = {k: sum(1 for r in results if r.get(k)) / n for k in keys}
    out["scenarios"] = len(results)
    out["false_confirmations"] = sum(1 for r in results if r.get("say_violations"))
    out["invented_availability"] = sum(1 for r in results if r.get("invented_availability"))
    return out
