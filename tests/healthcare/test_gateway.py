from __future__ import annotations

import httpx
import pytest

from miva_gateway.app import create_app
from miva_gateway.config import GatewayConfig
from miva_medivault.client import HttpAppointmentBackend
from tests.conftest import MutableClock

pytestmark = pytest.mark.postgres
KEY = {"X-MIVA-Key": "dev-console-key"}


async def test_text_test_call_end_to_end(
    backend: HttpAppointmentBackend, clock: MutableClock
) -> None:
    # Same fixed clock as the backend, so "tomorrow" doesn't depend on the day CI runs.
    app = create_app(GatewayConfig(), backend_factory=lambda: backend, clock=clock)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://gw") as c:
        assert (await c.post("/v1/test-calls", json={})).status_code == 401
        r = await c.post(
            "/v1/test-calls", json={"language": "en", "caller_id": "9876543210"}, headers=KEY
        )
        call = r.json()
        assert "AI assistant" in call["text"]
        url = f"/v1/test-calls/{call['call_id']}/turns"
        for text in ("book a skin doctor tomorrow at 10 am", "Kiran Patel", "yes"):
            out = (await c.post(url, json={"text": text}, headers=KEY)).json()
        assert "Shall I book" in out["text"]
        out = (await c.post(url, json={"text": "yes"}, headers=KEY)).json()
        assert out["backend_confirmed"] and out["summary"]["outcome"] == "booked"
        health = (await c.get("/healthz")).json()
        assert health["stt"] is False  # no models in CI


async def test_plivo_answer_url(backend: HttpAppointmentBackend) -> None:
    app = create_app(
        GatewayConfig(public_wss_base="wss://gw.example"), backend_factory=lambda: backend
    )
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://gw") as c:
        r = await c.post("/telephony/plivo/answer", data={"From": "919876543210"})
    assert "wss://gw.example/telephony/plivo/stream" in r.text
    assert "from=919876543210" in r.text


def test_production_refuses_dev_secrets() -> None:
    with pytest.raises(ValueError, match="MIVA_CONSOLE_KEY"):
        GatewayConfig.from_env({"MIVA_ENV": "production"})


def test_public_demo_needs_a_real_console_key() -> None:
    with pytest.raises(ValueError, match="MIVA_CONSOLE_KEY"):
        GatewayConfig.from_env({"MIVA_ENV": "demo"})
    key = "k" * 40
    assert GatewayConfig.from_env({"MIVA_ENV": "demo", "MIVA_CONSOLE_KEY": key}).console_key == key
