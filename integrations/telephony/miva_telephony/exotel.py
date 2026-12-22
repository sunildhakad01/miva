"""Exotel AgentStream "Voicebot" applet (bidirectional), per Exotel's developer docs.

Inbound events: ``connected``, ``start`` (stream_sid, call_sid, from, to, media_format),
``media`` (base64 raw PCM16 LE mono, 20 ms frames, 8 kHz default), ``dtmf``, ``mark``, ``stop``.
Outbound: ``media`` (chunks in whole 20 ms frames; ~100 ms recommended), ``mark``, ``clear``.
"""

from __future__ import annotations

import base64
import json
from typing import Any

from miva_common.audio import Float32, float_to_pcm16, pcm16_to_float, resample
from miva_telephony.media import Framer, HangupHook, TransferHook, WebSocketLike


class ExotelTransport:
    def __init__(
        self,
        ws: WebSocketLike,
        *,
        sample_rate: int = 8000,
        hangup_hook: HangupHook | None = None,
        transfer_hook: TransferHook | None = None,
    ) -> None:
        if sample_rate not in (8000, 16000, 24000):
            raise ValueError("Exotel supports 8000, 16000 or 24000 Hz")
        self.ws = ws
        self.rate = sample_rate
        self.stream_sid: str | None = None
        self.call_sid: str | None = None
        self.caller: str | None = None
        self.framer = Framer(sample_rate)
        self.hangup_hook = hangup_hook
        self.transfer_hook = transfer_hook
        self._mark = 0

    @property
    def chunk_bytes(self) -> int:
        """100 ms of PCM16: a whole number of 20 ms frames, as Exotel requires."""
        return self.rate // 10 * 2

    def on_message(self, raw: str) -> tuple[str, list[Float32]]:
        msg: dict[str, Any] = json.loads(raw)
        event = str(msg.get("event", ""))
        if event == "start":
            start = msg.get("start", {})
            self.stream_sid = start.get("stream_sid") or msg.get("stream_sid")
            self.call_sid = start.get("call_sid")
            self.caller = start.get("from")
            return event, []
        if event == "media":
            payload = base64.b64decode(msg["media"]["payload"])
            return event, self.framer.push(pcm16_to_float(payload))
        return event, []

    async def send_audio(self, audio: Float32, sample_rate: int) -> None:
        data = float_to_pcm16(resample(audio, sample_rate, self.rate))
        frame = self.rate // 50 * 2
        if len(data) % frame:
            data += b"\x00" * (frame - len(data) % frame)  # pad the last frame with silence
        for i in range(0, len(data), self.chunk_bytes):
            await self.ws.send_text(
                json.dumps(
                    {
                        "event": "media",
                        "stream_sid": self.stream_sid,
                        "media": {
                            "payload": base64.b64encode(data[i : i + self.chunk_bytes]).decode()
                        },
                    }
                )
            )
        self._mark += 1
        await self.ws.send_text(
            json.dumps(
                {"event": "mark", "stream_sid": self.stream_sid, "mark": {"name": f"m{self._mark}"}}
            )
        )

    async def clear(self) -> None:
        await self.ws.send_text(json.dumps({"event": "clear", "stream_sid": self.stream_sid}))

    async def hangup(self) -> None:
        if self.hangup_hook and self.call_sid:
            await self.hangup_hook(self.call_sid)
        await self.ws.close()

    async def transfer(self, target: str, summary: str) -> None:
        if self.transfer_hook and self.call_sid:
            await self.transfer_hook(self.call_sid, target, summary)

    async def send_event(self, event: dict[str, object]) -> None:
        return None
