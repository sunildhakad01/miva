"""LLM output is only accepted when it is grounded in what the caller said."""

from __future__ import annotations

import datetime as dt
import json
from typing import Any

import httpx

from miva_orchestrator.llm_nlu import LLMExtractor, OpenAICompatLLM, merge
from miva_orchestrator.nlu import Intent, understand
from miva_orchestrator.workflow import CallState

TODAY = dt.date(2026, 12, 21)
DOCTORS = [{"id": "D101", "name": "Dr. Anil Sharma", "specialty": "cardiology"}]


def test_invented_name_and_phone_rejected() -> None:
    u = understand("haan wahi time theek hai", TODAY)
    flags: list[str] = []
    merge(u, {"patient_name": "Rahul Sharma", "phone": "9876543210"}, TODAY, DOCTORS, flags)
    assert u.name is None and u.phone is None
    assert "llm_name_not_grounded" in flags and "llm_phone_ignored" in flags


def test_grounded_name_accepted() -> None:
    u = understand("patient ka naam hai Ramprasad Yadav ji", TODAY)
    u.name = None
    merge(u, {"patient_name": "Ramprasad Yadav"}, TODAY, DOCTORS, [])
    assert u.name == "Ramprasad Yadav"


def test_date_must_come_from_the_list() -> None:
    u = understand("uss din jab doctor free ho", TODAY)
    flags: list[str] = []
    merge(u, {"date": "2027-03-01"}, TODAY, DOCTORS, flags)
    assert u.date is None and "llm_date_rejected" in flags
    merge(u, {"date": "2026-12-24"}, TODAY, DOCTORS, flags)
    assert u.date is not None and u.date.date == dt.date(2026, 12, 24)


def test_rule_based_values_win() -> None:
    u = understand("kal dil ke doctor ko dikhana hai", TODAY)
    merge(
        u,
        {"date": "2026-12-30", "specialty": "dermatology", "doctor_id": "D999", "intent": "cancel"},
        TODAY,
        DOCTORS,
        [],
    )
    assert u.date is not None and u.date.date == dt.date(2026, 12, 22)
    assert u.specialty == "cardiology" and u.doctor_id is None
    assert Intent.CANCEL not in u.intents


async def test_extractor_over_http_with_thinking_tags() -> None:
    seen: dict[str, Any] = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(json.loads(req.content))
        content = '<think>hmm</think>{"intent":"book","specialty":"cardiology","date":"2026-12-23"}'
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://llm"
    ) as client:
        ex = LLMExtractor(OpenAICompatLLM(client), DOCTORS)
        state = CallState(call_id="c", caller_id=None, language="hi")
        u = await ex.fill(
            understand("woh heart wale doctor ke paas jaana hai", TODAY), state, TODAY
        )
    assert u.date is not None and u.date.date == dt.date(2026, 12, 23)
    assert "2026-12-23 = Wednesday" in seen["messages"][0]["content"]
    assert seen["temperature"] == 0.0
