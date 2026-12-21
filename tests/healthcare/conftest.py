from __future__ import annotations

import datetime as dt
from collections.abc import AsyncIterator, Callable
from pathlib import Path

import httpx
import pytest

from miva_medivault.client import HttpAppointmentBackend
from miva_mock_backend.app import create_app
from miva_mock_backend.store import Store
from miva_orchestrator.agent_config import AgentConfig, load
from miva_orchestrator.workflow import AgentTurn, Workflow
from tests.conftest import MutableClock

TEMPLATE = Path(__file__).resolve().parents[2] / "verticals/healthcare/templates"


@pytest.fixture
def agent_config() -> AgentConfig:
    return load(TEMPLATE / "medivault-demo.agent.json")


@pytest.fixture
async def backend(store: Store) -> AsyncIterator[HttpAppointmentBackend]:
    app = create_app(store)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://mock"
    ) as client:
        yield HttpAppointmentBackend(client, "dev-token-medivault-demo", retries=0)


class Call:
    """A scripted text call against the real workflow and the mock backend."""

    def __init__(self, wf: Workflow) -> None:
        self.wf = wf
        self.turns: list[AgentTurn] = [wf.greeting()]

    async def say(self, text: str) -> AgentTurn:
        turn = await self.wf.handle(text)
        self.turns.append(turn)
        return turn

    @property
    def last(self) -> str:
        return self.turns[-1].text


@pytest.fixture
def make_call(
    backend: HttpAppointmentBackend, agent_config: AgentConfig, clock: MutableClock
) -> Callable[..., Call]:
    counter = iter(range(1, 10_000))

    def _make(caller_id: str | None = None, lang: str = "hi") -> Call:
        cfg = agent_config.model_copy(update={"default_language": lang})
        wf = Workflow(backend, cfg, f"call-{next(counter)}", caller_id, clock=clock)
        return Call(wf)

    return _make


def ist(y: int, m: int, d: int, h: int = 9) -> dt.datetime:
    from miva_mock_backend.store import IST

    return dt.datetime(y, m, d, h, tzinfo=IST)
