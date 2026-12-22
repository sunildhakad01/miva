"""Voice loop with scripted STT and a tone TTS (no GPU). Checks wiring, barge-in and metrics;
the timings here are CPU test-double timings, not model latency."""

from __future__ import annotations

import asyncio
from collections.abc import Callable

import numpy as np
import pytest

from miva_common.audio import Float32
from miva_orchestrator.voice.providers import ScriptedSTT, ToneTTS
from miva_orchestrator.voice.session import VoiceSession
from tests.healthcare.conftest import Call

pytestmark = pytest.mark.postgres
FRAME = 320  # 20 ms at 16 kHz


class RecordingTransport:
    def __init__(self) -> None:
        self.audio_chunks = 0
        self.clears = 0
        self.events: list[dict[str, object]] = []
        self.transferred: tuple[str, str] | None = None
        self.hung_up = False

    async def send_audio(self, audio: Float32, sample_rate: int) -> None:
        self.audio_chunks += 1

    async def clear(self) -> None:
        self.clears += 1

    async def hangup(self) -> None:
        self.hung_up = True

    async def transfer(self, target: str, summary: str) -> None:
        self.transferred = (target, summary)

    async def send_event(self, event: dict[str, object]) -> None:
        self.events.append(event)


def frames(kind: str, ms: int) -> list[Float32]:
    rng = np.random.default_rng(0)
    n = ms // 20
    if kind == "speech":
        return [(0.3 * rng.standard_normal(FRAME)).astype(np.float32) for _ in range(n)]
    return [(0.001 * rng.standard_normal(FRAME)).astype(np.float32) for _ in range(n)]


async def feed(session: VoiceSession, chunks: list[Float32]) -> None:
    for f in chunks:
        await session.push_audio(f)


async def test_voice_turns_and_metrics(make_call: Callable[..., Call]) -> None:
    call = make_call(lang="en")
    transport = RecordingTransport()
    stt = ScriptedSTT(["cardiology tomorrow at 10 am", "Ravi Kumar"])
    session = VoiceSession(call.wf, stt, ToneTTS(seconds_per_sentence=0.05), transport)
    await session.start()
    await asyncio.sleep(0.2)  # greeting plays out
    for _ in range(2):
        await feed(session, frames("silence", 200) + frames("speech", 800) + frames("silence", 800))
        assert session._turn_task is not None
        await session._turn_task
        await asyncio.sleep(0.15)
    texts = [e["text"] for e in transport.events if e["type"] == "agent"]
    assert "name" in str(texts[1]) and "mobile" in str(texts[2])
    assert [m.transcript for m in session.metrics.turns] == [
        "cardiology tomorrow at 10 am",
        "Ravi Kumar",
    ]
    assert all(m.eot_to_first_audio_ms > 0 for m in session.metrics.turns)
    assert len(stt.heard) == 2 and stt.heard[0] >= 16000 * 0.8  # the whole utterance reached STT


async def test_barge_in_clears_playback(make_call: Callable[..., Call]) -> None:
    call = make_call(lang="en")
    transport = RecordingTransport()
    session = VoiceSession(call.wf, ScriptedSTT([]), ToneTTS(seconds_per_sentence=2.0), transport)
    await session.start()
    await asyncio.sleep(0.05)
    assert session.agent_speaking
    await feed(session, frames("speech", 100))
    assert transport.clears == 1 and len(session.metrics.barge_in_ms) == 1
    assert not session.agent_speaking


async def test_emergency_transfers_after_speaking(make_call: Callable[..., Call]) -> None:
    call = make_call(lang="en")
    transport = RecordingTransport()
    session = VoiceSession(
        call.wf,
        ScriptedSTT(["my father has chest pain"]),
        ToneTTS(seconds_per_sentence=0.02),
        transport,
    )
    await session.start()
    await asyncio.sleep(0.1)
    await feed(session, frames("speech", 600) + frames("silence", 700))
    assert session._turn_task is not None
    await session._turn_task
    assert transport.transferred is not None and "emergency" in transport.transferred[1]
    assert session.closed and transport.events[-1]["type"] == "summary"


class ClosedTransport(RecordingTransport):
    async def send_event(self, event: dict[str, object]) -> None:
        if event.get("type") == "summary":
            raise RuntimeError("websocket already closed")
        await super().send_event(event)


async def test_caller_hangs_up_first_summary_is_logged(
    make_call: Callable[..., Call], caplog: pytest.LogCaptureFixture
) -> None:
    import logging

    call = make_call(lang="en")
    session = VoiceSession(
        call.wf, ScriptedSTT([]), ToneTTS(seconds_per_sentence=0.01), ClosedTransport()
    )
    await session.start()
    with caplog.at_level(logging.INFO, logger="miva_orchestrator.voice.session"):
        await session.close()  # must not raise
    assert session.closed
    assert any("call summary" in r.message and '"outcome"' in r.message for r in caplog.records)
