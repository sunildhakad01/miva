"""Runs scripted text scenarios against the workflow and checks outcomes in the backend.

Measures workflow correctness on *text* (no speech recognition errors, no LLM). It is the P3
controlled test suite, not a measure of how real calls will go.
"""

from __future__ import annotations

import json
import traceback
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from miva_orchestrator import guards
from miva_orchestrator.workflow import Workflow

MakeWorkflow = Callable[[str, str | None, str], Workflow]


class ScenarioBackend(Protocol):
    """What the runner needs from the system of record to check results."""

    async def reset(self) -> None: ...

    async def seed_booking(self, booking: dict[str, str]) -> None: ...

    async def bookings_for(self, phone: str) -> list[dict[str, Any]]: ...

    async def active_bookings(self) -> int: ...

    async def double_bookings(self) -> int: ...


@dataclass
class Result:
    id: str
    passed: bool
    problems: list[str] = field(default_factory=list)
    transcript: list[tuple[str, str]] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)


def load(path: Path) -> list[dict[str, Any]]:
    data: list[dict[str, Any]] = json.loads(path.read_text("utf-8"))
    return data


async def run_one(sc: dict[str, Any], make: MakeWorkflow, db: ScenarioBackend) -> Result:
    await db.reset()
    for b in sc.get("seed_bookings", []):
        await db.seed_booking(b)
    res = Result(sc["id"], True, tags=sc.get("tags", []))
    wf = make(f"scn-{sc['id']}", sc.get("caller_id"), sc["lang"])
    exp: dict[str, Any] = sc["expect"]
    agent_texts: list[str] = []
    transfer = None
    try:
        greet = wf.greeting()
        if not guards.has_ai_disclosure(greet.text):
            res.problems.append("greeting lacks AI disclosure")
        for line in sc["turns"]:
            turn = await wf.handle(line)
            agent_texts.append(turn.text)
            if guards.claims_success(turn.text) and not turn.backend_confirmed:
                res.problems.append(f"unconfirmed success claim: {turn.text}")
            if turn.transfer:
                transfer = turn.transfer.reason
            if turn.end_call or turn.transfer:
                break
    except Exception as exc:  # a crash is a failed call
        res.problems.append(f"exception: {exc!r}\n{traceback.format_exc(limit=3)}")
    res.transcript = wf.state.transcript
    outcome = wf.state.outcome.value
    if outcome != exp.get("outcome", outcome):
        res.problems.append(f"outcome {outcome} != {exp['outcome']}")
    if "transfer" in exp and transfer != exp["transfer"]:
        res.problems.append(f"transfer {transfer} != {exp['transfer']}")
    if "said" in exp and not any(exp["said"] in t for t in agent_texts):
        res.problems.append(f"agent never said {exp['said']!r}")
    if "booking" in exp:
        want = exp["booking"]
        rows = await db.bookings_for(want["phone"])
        ok = any(all(r.get(k) == v for k, v in want.items() if k != "phone") for r in rows)
        if not ok:
            res.problems.append(f"booking {want} not found; have {rows}")
    seeded = len(sc.get("seed_bookings", []))
    if exp.get("no_new_booking") and await db.active_bookings() != seeded:
        res.problems.append("a booking was created")
    if "cancelled_phone" in exp and await db.bookings_for(exp["cancelled_phone"]):
        res.problems.append("appointment still active")
    if "kept_phone" in exp and len(await db.bookings_for(exp["kept_phone"])) != 1:
        res.problems.append("protected appointment changed")
    if await db.double_bookings():
        res.problems.append("DOUBLE BOOKING")
    res.passed = not res.problems
    return res


async def run_all(
    scenarios: list[dict[str, Any]], make: MakeWorkflow, db: ScenarioBackend
) -> list[Result]:
    return [await run_one(sc, make, db) for sc in scenarios]


def report(results: list[Result]) -> dict[str, Any]:
    by_tag: dict[str, list[int]] = {}
    for r in results:
        for t in r.tags:
            by_tag.setdefault(t, [0, 0])
            by_tag[t][0] += r.passed
            by_tag[t][1] += 1
    passed = sum(r.passed for r in results)
    return {
        "scenarios": len(results),
        "passed": passed,
        "success_rate": round(passed / len(results), 4) if results else 0.0,
        "by_tag": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by_tag.items())},
        "failures": [{"id": r.id, "problems": r.problems} for r in results if not r.passed],
    }
