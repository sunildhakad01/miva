"""One call's voice loop.

Timing notes, so numbers are not over-read:
- ``eot_to_first_audio_ms`` starts when the segmenter *decides* the turn ended, i.e. after the
  end-of-turn silence window (600 ms by default). The caller-perceived gap is that window plus
  this number plus network and jitter-buffer delay.
- ``barge_in_ms`` is from the speech-start decision to the transport clear call, server side.
  VAD onset (60 ms) and the carrier's playback buffer come on top.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field

from miva_common.audio import Float32
from miva_orchestrator.voice.interfaces import STT, TTS, Transport
from miva_orchestrator.voice.vad import EnergyVAD, TurnEvent, TurnSegmenter
from miva_orchestrator.workflow import AgentTurn, Workflow

log = logging.getLogger(__name__)


@dataclass
class TurnMetrics:
    turn: int
    stt_ms: float = 0.0
    workflow_ms: float = 0.0
    tts_first_chunk_ms: float = 0.0
    eot_to_first_audio_ms: float = 0.0
    interrupted: bool = False
    transcript: str = ""


@dataclass
class SessionMetrics:
    turns: list[TurnMetrics] = field(default_factory=list)
    barge_in_ms: list[float] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        return {"turns": [asdict(t) for t in self.turns], "barge_in_ms": self.barge_in_ms}


class VoiceSession:
    def __init__(
        self,
        workflow: Workflow,
        stt: STT,
        tts: TTS,
        transport: Transport,
        *,
        segmenter: TurnSegmenter | None = None,
        clock: Callable[[], float] = time.perf_counter,  # monotonic ticks at ~16 ms on Windows
    ) -> None:
        self.workflow = workflow
        self.stt = stt
        self.tts = tts
        self.transport = transport
        self.segmenter = segmenter or TurnSegmenter(EnergyVAD())
        self.clock = clock
        self.metrics = SessionMetrics()
        self.speaking_until = 0.0
        self.closed = False
        self._speak_task: asyncio.Task[None] | None = None
        self._turn_task: asyncio.Task[None] | None = None
        self._lock = asyncio.Lock()
        self._turns = 0

    @property
    def agent_speaking(self) -> bool:
        busy = self._speak_task is not None and not self._speak_task.done()
        return busy or self.clock() < self.speaking_until

    async def start(self) -> None:
        turn = self.workflow.greeting()
        await self.transport.send_event({"type": "agent", "text": turn.text})
        self._speak_task = asyncio.create_task(self._speak(turn.text, None))

    async def push_audio(self, frame: Float32) -> None:
        """Feed one 20 ms frame of 16 kHz mono float32 caller audio."""
        if self.closed:
            return
        event = self.segmenter.push(frame)
        if event == TurnEvent.SPEECH_START and self.agent_speaking:
            await self._barge_in()
        elif event == TurnEvent.TURN_END:
            audio = self.segmenter.take_audio()
            eot = self.clock()
            prev = self._turn_task
            self._turn_task = asyncio.create_task(self._handle_turn(audio, eot, prev))

    async def _barge_in(self) -> None:
        t0 = self.clock()
        if self._speak_task is not None and not self._speak_task.done():
            self._speak_task.cancel()
        await self.transport.clear()
        self.speaking_until = self.clock()
        self.metrics.barge_in_ms.append((self.clock() - t0) * 1000)
        if self.metrics.turns:
            self.metrics.turns[-1].interrupted = True

    async def _handle_turn(
        self, audio: Float32, eot: float, prev: asyncio.Task[None] | None
    ) -> None:
        if prev is not None:
            await asyncio.gather(prev, return_exceptions=True)
        async with self._lock:
            if self.closed:
                return
            self._turns += 1
            m = TurnMetrics(turn=self._turns)
            t0 = self.clock()
            text = (await self.stt.transcribe(audio, self.workflow.state.language)).strip()
            m.stt_ms = (self.clock() - t0) * 1000
            m.transcript = text
            if not text:
                return
            await self.transport.send_event({"type": "caller", "text": text})
            t1 = self.clock()
            turn = await self.workflow.handle(text)
            m.workflow_ms = (self.clock() - t1) * 1000
            self.metrics.turns.append(m)
            await self.transport.send_event({"type": "agent", "text": turn.text})
            self._speak_task = asyncio.create_task(self._speak(turn.text, (m, eot)))
            await asyncio.gather(self._speak_task, return_exceptions=True)
            await self._after(turn)

    async def _speak(self, text: str, timing: tuple[TurnMetrics, float] | None) -> None:
        first = True
        t0 = self.clock()
        async for chunk in self.tts.stream(text, self.workflow.state.language):
            if first and timing is not None:
                m, eot = timing
                m.tts_first_chunk_ms = (self.clock() - t0) * 1000
                m.eot_to_first_audio_ms = (self.clock() - eot) * 1000
            first = False
            await self.transport.send_audio(chunk, self.tts.sample_rate)
            now = self.clock()
            self.speaking_until = max(self.speaking_until, now) + len(chunk) / self.tts.sample_rate

    async def _after(self, turn: AgentTurn) -> None:
        if not (turn.end_call or turn.transfer):
            return
        # Let the last sentence play before hanging up or transferring.
        wait = self.speaking_until - self.clock()
        if wait > 0:
            await asyncio.sleep(min(wait, 15.0))
        if turn.transfer is not None:
            await self.transport.transfer(turn.transfer.target, turn.transfer.summary)
        else:
            await self.transport.hangup()
        await self.close()

    async def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        if self._speak_task is not None and not self._speak_task.done():
            self._speak_task.cancel()
        summary = {"type": "summary", **self.workflow.summary(), "metrics": self.metrics.as_dict()}
        # Log first: the caller may already have hung up, and the summary must not be lost.
        log.info("call summary: %s", json.dumps(summary, ensure_ascii=False, default=str))
        try:
            await self.transport.send_event(summary)
        except Exception:  # transport already closed (caller hung up first)
            log.info("transport closed before the summary could be sent")
