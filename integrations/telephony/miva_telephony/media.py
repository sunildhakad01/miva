"""Shared media-stream plumbing: frame the caller's audio into 20 ms / 16 kHz frames."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, Protocol

import numpy as np

from miva_common.audio import Float32, resample

FRAME_16K = 320


class WebSocketLike(Protocol):
    async def send_text(self, data: str) -> None: ...

    async def close(self, code: int = 1000) -> None: ...


TransferHook = Callable[[str, str, str], Awaitable[None]]  # (call_id, target, summary)
HangupHook = Callable[[str], Awaitable[None]]  # (call_id)


class Framer:
    """Accumulates caller audio at the carrier's rate and yields 20 ms frames at 16 kHz."""

    def __init__(self, src_rate: int) -> None:
        self.src_rate = src_rate
        self.buf = np.zeros(0, dtype=np.float32)

    def push(self, audio: Float32) -> list[Float32]:
        up = resample(audio, self.src_rate, 16000)
        self.buf = np.concatenate([self.buf, up])
        out = []
        while len(self.buf) >= FRAME_16K:
            out.append(self.buf[:FRAME_16K].astype(np.float32))
            self.buf = self.buf[FRAME_16K:]
        return out


def call_meta(**kw: Any) -> dict[str, Any]:
    return {k: v for k, v in kw.items() if v is not None}
