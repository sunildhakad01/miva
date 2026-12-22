from __future__ import annotations

import base64
import datetime as dt
import json

import numpy as np

from miva_common.audio import float_to_pcm16, mulaw_encode
from miva_telephony import exotel, outbound, plivo

IST = outbound.IST


class FakeWS:
    def __init__(self) -> None:
        self.sent: list[dict[str, object]] = []
        self.closed = False

    async def send_text(self, data: str) -> None:
        self.sent.append(json.loads(data))

    async def close(self, code: int = 1000) -> None:
        self.closed = True


def _tone(sr: int, ms: int) -> np.ndarray:
    t = np.arange(sr * ms // 1000) / sr
    return (0.3 * np.sin(2 * np.pi * 300 * t)).astype(np.float32)


def test_plivo_answer_xml_opens_bidirectional_mulaw_stream() -> None:
    xml = plivo.answer_xml("wss://gw.example/telephony/plivo/stream?tenant=t&x=1")
    assert 'bidirectional="true"' in xml and "audio/x-mulaw;rate=8000" in xml
    assert "&amp;x=1" in xml


async def test_plivo_media_roundtrip_and_clear() -> None:
    ws = FakeWS()
    tr = plivo.PlivoTransport(ws)
    tr.on_message(json.dumps({"event": "start", "start": {"callId": "c1", "streamId": "s1"}}))
    payload = base64.b64encode(mulaw_encode(_tone(8000, 100))).decode()
    event, frames = tr.on_message(json.dumps({"event": "media", "media": {"payload": payload}}))
    assert event == "media" and len(frames) == 5 and len(frames[0]) == 320
    await tr.send_audio(_tone(24000, 200), 24000)
    play = ws.sent[-1]
    assert play["event"] == "playAudio"
    media = play["media"]
    assert isinstance(media, dict) and media["sampleRate"] == 8000
    assert len(base64.b64decode(str(media["payload"]))) == 1600
    await tr.clear()
    assert ws.sent[-1] == {"event": "clearAudio", "streamId": "s1"}


async def test_exotel_chunks_are_whole_frames() -> None:
    ws = FakeWS()
    tr = exotel.ExotelTransport(ws)
    tr.on_message(
        json.dumps(
            {
                "event": "start",
                "start": {"stream_sid": "s9", "call_sid": "c9", "from": "09876543210"},
            }
        )
    )
    assert tr.caller == "09876543210"
    payload = base64.b64encode(float_to_pcm16(_tone(8000, 40))).decode()
    _, frames = tr.on_message(
        json.dumps({"event": "media", "stream_sid": "s9", "media": {"payload": payload}})
    )
    assert len(frames) == 2
    await tr.send_audio(_tone(16000, 250), 16000)
    media = [m for m in ws.sent if m["event"] == "media"]
    sizes = [
        len(base64.b64decode(str(m["media"]["payload"])))  # type: ignore[index]
        for m in media
    ]
    assert all(s % 320 == 0 for s in sizes) and sizes[0] == 1600
    assert ws.sent[-1]["event"] == "mark"
    await tr.clear()
    assert ws.sent[-1] == {"event": "clear", "stream_sid": "s9"}


def _policy(**kw: object) -> outbound.CampaignPolicy:
    base: dict[str, object] = {
        "category": outbound.Category.SERVICE,
        "purpose": "appointment_reminder",
        "sender_registered": True,
    }
    base.update(kw)
    return outbound.CampaignPolicy(**base)  # type: ignore[arg-type]


NOON = dt.datetime(2026, 12, 21, 12, 0, tzinfo=IST)
CONSENTED = outbound.Contact("9876543210", NOON - dt.timedelta(days=3), "appointment_reminder")


def test_outbound_requires_consent_for_the_purpose() -> None:
    no_consent = outbound.Contact("9876543210", None, None)
    assert outbound.check(no_consent, _policy(), NOON).reason == "no_consent_for_purpose"
    other = outbound.Contact("9876543210", NOON, "marketing")
    assert not outbound.check(other, _policy(), NOON).allowed
    assert outbound.check(CONSENTED, _policy(), NOON).allowed


def test_outbound_window_registration_and_dnd() -> None:
    late = NOON.replace(hour=21, minute=30)
    assert outbound.check(CONSENTED, _policy(), late).reason == "outside_calling_window"
    assert outbound.check(CONSENTED, _policy(sender_registered=False), NOON).reason == (
        "sender_not_registered"
    )
    promo = _policy(category=outbound.Category.PROMOTIONAL)
    assert outbound.check(CONSENTED, promo, NOON).reason == "dnd_not_checked"
    on_dnd = outbound.Contact(
        "9876543210", NOON, "appointment_reminder", on_dnd=True, dnd_checked_at=NOON
    )
    assert outbound.check(on_dnd, promo, NOON).reason == "on_dnd"
