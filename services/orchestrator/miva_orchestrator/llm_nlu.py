"""Optional LLM extractor (Gemma 4 12B primary, Qwen3-8B backup) behind an OpenAI-compatible API.

The laptop benchmarks (research/benchmarks, 2026-12-15 and 2026-12-21) showed no small model is
reliable enough to drive bookings, so here the model is only a second opinion on *understanding*.
It never speaks to the caller and never triggers a transaction. Its output is accepted only when:

- the field was not already understood by the rule-based NLU;
- intent, specialty and doctor are from closed lists;
- the date is one of the dates the code listed (the model never does calendar maths);
- a patient name appears word-for-word in what the caller said (no invented names);
- a phone number is never taken from the model at all.

Served by llama.cpp (``llama-server``) on the laptop or vLLM on a GPU host.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import re
from typing import TYPE_CHECKING, Any

import httpx

from miva_orchestrator.dates import DateResult, TimeResult
from miva_orchestrator.nlu import SPECIALTIES, Intent, Understanding, clean_name
from miva_orchestrator.text import normalise

if TYPE_CHECKING:
    from miva_orchestrator.workflow import CallState

log = logging.getLogger(__name__)

EN_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
HI_DAYS = ("सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार")
LLM_INTENTS = (
    "book",
    "reschedule",
    "cancel",
    "status",
    "fees",
    "timings",
    "location",
    "human",
    "goodbye",
    "none",
)

SYSTEM = """You extract structured data from one caller utterance to a clinic's phone line.
The caller may speak Hindi, English or Hinglish. Reply with ONE JSON object and nothing else:
{{"intent": one of {intents},
  "specialty": one of {specialties} or null,
  "doctor_id": one of {doctor_ids} or null,
  "date": a date copied from the DATE LIST or null,
  "time": "HH:MM" 24-hour or null,
  "yes_no": "yes", "no" or null,
  "patient_name": the name exactly as the caller said it, or null}}
Rules: never guess. Use null when the caller did not say it. Never calculate dates: copy the
matching line from the DATE LIST. Never invent or complete a name.
Doctors: {doctors}
DATE LIST:
{dates}
The agent's last question was: {question}"""


def date_list(today: dt.date, days: int = 14) -> list[tuple[dt.date, str]]:
    rel = {0: "today / aaj / आज", 1: "tomorrow / kal / कल", 2: "day after tomorrow / parson / परसों"}
    out = []
    for i in range(days):
        d = today + dt.timedelta(days=i)
        label = f"{d.isoformat()} = {EN_DAYS[d.weekday()]} / {HI_DAYS[d.weekday()]}"
        if i in rel:
            label += f", {rel[i]}"
        out.append((d, label))
    return out


def _extract_json(raw: str) -> dict[str, Any] | None:
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.S)
    m = re.search(r"\{.*\}", raw, flags=re.S)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


class OpenAICompatLLM:
    """Minimal chat-completions client (llama.cpp server, vLLM, SGLang)."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        model: str = "local",
        *,
        timeout: float = 4.0,
        max_tokens: int = 160,
    ) -> None:
        self.client = client
        self.model = model
        self.timeout = timeout
        self.max_tokens = max_tokens

    async def complete(self, messages: list[dict[str, str]]) -> str:
        r = await self.client.post(
            "/v1/chat/completions",
            timeout=self.timeout,
            json={
                "model": self.model,
                "messages": messages,
                "temperature": 0.0,
                "max_tokens": self.max_tokens,
                # Qwen3 / Gemma thinking off: the laptop tests ran with thinking off.
                "chat_template_kwargs": {"enable_thinking": False},
            },
        )
        r.raise_for_status()
        content: str = r.json()["choices"][0]["message"]["content"] or ""
        return content


class LLMExtractor:
    def __init__(self, llm: OpenAICompatLLM, doctors: list[dict[str, Any]]) -> None:
        self.llm = llm
        self.doctors = doctors

    def _prompt(self, state: CallState, today: dt.date) -> str:
        docs = "; ".join(f"{d['id']}={d['name']} ({d['specialty']})" for d in self.doctors)
        return SYSTEM.format(
            intents=list(LLM_INTENTS),
            specialties=list(SPECIALTIES),
            doctor_ids=[d["id"] for d in self.doctors],
            doctors=docs,
            dates="\n".join(label for _, label in date_list(today)),
            question=state.last_prompt or "(greeting)",
        )

    async def fill(self, u: Understanding, state: CallState, today: dt.date) -> Understanding:
        raw = await self.llm.complete(
            [
                {"role": "system", "content": self._prompt(state, today)},
                {"role": "user", "content": u.text},
            ]
        )
        data = _extract_json(raw)
        if data is None:
            state.flags.append("llm_unparseable")
            return u
        merge(u, data, today, self.doctors, state.flags)
        return u


def merge(
    u: Understanding,
    data: dict[str, Any],
    today: dt.date,
    doctors: list[dict[str, Any]],
    flags: list[str],
) -> Understanding:
    """Fill gaps in ``u`` from model output, keeping only values that pass validation."""
    intent = data.get("intent")
    if not u.intents and intent in LLM_INTENTS and intent != "none":
        u.intents.add(Intent(intent))
    spec = data.get("specialty")
    if u.specialty is None and spec in SPECIALTIES:
        u.specialty = spec
    doc = data.get("doctor_id")
    if doc and any(d["id"] == doc for d in doctors):
        u.doctor_id = str(doc)
    raw_date = data.get("date")
    if u.date is None and isinstance(raw_date, str):
        allowed = {d.isoformat(): d for d, _ in date_list(today)}
        iso = raw_date.strip()[:10]
        if iso in allowed:
            u.date = DateResult(allowed[iso])
        else:
            flags.append("llm_date_rejected")
    raw_time = data.get("time")
    if u.time is None and isinstance(raw_time, str) and re.fullmatch(r"\d{1,2}:\d{2}", raw_time):
        h, m = (int(x) for x in raw_time.split(":"))
        if 0 <= h <= 23 and 0 <= m <= 59:
            u.time = TimeResult((dt.time(h, m),), period_given=True)
    yn = data.get("yes_no")
    if u.yes is None and yn in ("yes", "no"):
        u.yes = yn == "yes"
    name = data.get("patient_name")
    if u.name is None and isinstance(name, str) and name.strip():
        spoken = set(normalise(u.text).split())
        words = normalise(name).split()
        if words and all(w in spoken for w in words) and clean_name(name):
            u.name = clean_name(name)
        else:
            flags.append("llm_name_not_grounded")
    if data.get("phone"):
        flags.append("llm_phone_ignored")
    return u
