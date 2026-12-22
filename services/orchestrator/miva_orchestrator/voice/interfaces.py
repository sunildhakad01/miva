"""Provider-agnostic interfaces. Models and carriers are swapped by configuration."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol

from miva_common.audio import Float32

SAMPLE_RATE = 16000  # internal rate for VAD and STT


class STT(Protocol):
    async def transcribe(self, audio: Float32, language: str) -> str: ...


class TTS(Protocol):
    sample_rate: int

    def stream(self, text: str, language: str) -> AsyncIterator[Float32]:
        """Yield audio chunks as soon as each is ready (sentence by sentence or finer)."""
        ...


class Transport(Protocol):
    """One call's media connection (browser WebSocket, telephony media stream, ...)."""

    async def send_audio(self, audio: Float32, sample_rate: int) -> None: ...

    async def clear(self) -> None:
        """Drop audio queued for playback (barge-in)."""
        ...

    async def hangup(self) -> None: ...

    async def transfer(self, target: str, summary: str) -> None: ...

    async def send_event(self, event: dict[str, object]) -> None:
        """Optional text events (transcripts, metrics) for test clients."""
        ...
