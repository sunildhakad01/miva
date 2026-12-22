"""Plivo Audio Streams (bidirectional), per Plivo's audio-streaming protocol reference.

Inbound events: ``start`` (callId, streamId, mediaFormat), ``media`` (base64 payload, ~20 ms),
``dtmf``, ``playedStream``, ``clearedAudio``. Outbound: ``playAudio``, ``clearAudio``,
``checkpoint``. Audio here: ``audio/x-mulaw;rate=8000``.

Hang-up and transfer are REST calls on Plivo's Call API, which need account credentials, so
they are injected as hooks (``hangup_hook``, ``transfer_hook``).
"""

from __future__ import annotations

import base64
import json
from typing import Any
from xml.sax.saxutils import escape

from miva_common.audio import Float32, mulaw_decode, mulaw_encode, resample
from miva_telephony.media import Framer, HangupHook, TransferHook, WebSocketLike

CONTENT_TYPE = "audio/x-mulaw;rate=8000"


def answer_xml(stream_url: str, *, extra_headers: dict[str, str] | None = None) -> str:
    """XML returned to Plivo's answer URL: open a bidirectional stream to ``stream_url``."""
    attrs = f'bidirectional="true" keepCallAlive="true" contentType="{CONTENT_TYPE}"'
    if extra_headers:
        hdr = ";".join(f"{k}={v}" for k, v in extra_headers.items())
        attrs += f' extraHeaders="{escape(hdr)}"'
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>\n<Response>\n'
        f"    <Stream {attrs}>{escape(stream_url)}</Stream>\n</Response>"
    )


class PlivoTransport:
    def __init__(
        self,
        ws: WebSocketLike,
        *,
        hangup_hook: HangupHook | None = None,
        transfer_hook: TransferHook | None = None,
    ) -> None:
        self.ws = ws
        self.stream_id: str | None = None
        self.call_id: str | None = None
        self.caller: str | None = None
        self.framer = Framer(8000)
        self.hangup_hook = hangup_hook
        self.transfer_hook = transfer_hook

    def on_message(self, raw: str) -> tuple[str, list[Float32]]:
        """Parse one inbound message. Returns (event name, 16 kHz frames for the session)."""
        msg: dict[str, Any] = json.loads(raw)
        event = str(msg.get("event", ""))
        if event == "start":
            start = msg.get("start", {})
            self.stream_id = start.get("streamId") or msg.get("streamId")
            self.call_id = start.get("callId")
            headers = msg.get("extra_headers") or {}
            if isinstance(headers, str):
                headers = dict(p.split("=", 1) for p in headers.split(";") if "=" in p)
            self.caller = headers.get("from") if isinstance(headers, dict) else None
            return event, []
        if event == "media":
            payload = base64.b64decode(msg["media"]["payload"])
            return event, self.framer.push(mulaw_decode(payload))
        return event, []

    async def send_audio(self, audio: Float32, sample_rate: int) -> None:
        pcm8k = resample(audio, sample_rate, 8000)
        await self.ws.send_text(
            json.dumps(
                {
                    "event": "playAudio",
                    "media": {
                        "contentType": "audio/x-mulaw",
                        "sampleRate": 8000,
                        "payload": base64.b64encode(mulaw_encode(pcm8k)).decode(),
                    },
                }
            )
        )

    async def clear(self) -> None:
        await self.ws.send_text(json.dumps({"event": "clearAudio", "streamId": self.stream_id}))

    async def hangup(self) -> None:
        if self.hangup_hook and self.call_id:
            await self.hangup_hook(self.call_id)
        await self.ws.close()

    async def transfer(self, target: str, summary: str) -> None:
        if self.transfer_hook and self.call_id:
            await self.transfer_hook(self.call_id, target, summary)

    async def send_event(self, event: dict[str, object]) -> None:
        return None  # carriers don't take text events
