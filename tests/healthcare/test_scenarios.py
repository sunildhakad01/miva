"""P3 gate: >= 98% workflow success on the scripted scenario suite, zero double bookings."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from miva_medivault.client import HttpAppointmentBackend
from miva_mock_backend.store import Store
from miva_orchestrator import scenario_runner
from miva_orchestrator.agent_config import AgentConfig
from miva_orchestrator.workflow import Workflow
from tests.conftest import MutableClock
from tests.healthcare.scenario_db import StoreScenarioDB

pytestmark = pytest.mark.postgres
SCENARIOS = Path(__file__).resolve().parents[2] / "evaluation/healthcare/scenarios.json"


async def test_scenario_suite(
    store: Store, backend: HttpAppointmentBackend, agent_config: AgentConfig, clock: MutableClock
) -> None:
    def make(call_id: str, caller_id: str | None, lang: str) -> Workflow:
        cfg = agent_config.model_copy(update={"default_language": lang})
        return Workflow(backend, cfg, call_id, caller_id, clock=clock)

    results = await scenario_runner.run_all(
        scenario_runner.load(SCENARIOS), make, StoreScenarioDB(store)
    )
    rep = scenario_runner.report(results)
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    assert not any("DOUBLE BOOKING" in p for f in rep["failures"] for p in f["problems"])
    assert rep["success_rate"] >= 0.98, rep["failures"]


HELDOUT = [
    SCENARIOS.with_name("heldout_scenarios.json"),
    SCENARIOS.with_name("heldout2_scenarios.json"),
]


async def test_heldout_suites(
    store: Store, backend: HttpAppointmentBackend, agent_config: AgentConfig, clock: MutableClock
) -> None:
    """Scenarios written after the main suite passed. First-run results (before the fixes they
    prompted) are recorded in docs/EXPERIMENT_LOG.md; they now run as regression tests."""

    def make(call_id: str, caller_id: str | None, lang: str) -> Workflow:
        cfg = agent_config.model_copy(update={"default_language": lang})
        return Workflow(backend, cfg, call_id, caller_id, clock=clock)

    scenarios = [sc for path in HELDOUT for sc in scenario_runner.load(path)]
    results = await scenario_runner.run_all(scenarios, make, StoreScenarioDB(store))
    rep = scenario_runner.report(results)
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    assert rep["success_rate"] >= 0.98, rep["failures"]
