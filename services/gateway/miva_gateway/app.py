"""Gateway HTTP/WebSocket app.

- ``/v1/test-calls``: text test calls (no GPU), for customers and CI.
- ``/v1/browser-call``: browser voice test call (16 kHz PCM16 over WebSocket).
- ``/telephony/plivo/*`` and ``/telephony/exotel/stream``: carrier media streams.
- ``/test-client``: the browser test page.

Run: ``uv run uvicorn miva_gateway.app:create_app --factory --port 8000`` with PYTHONPATH set to
the package directories (see docs/RUNBOOK.md).
"""

from __future__ import annotations

import asyncio
import datetime as dt
import hmac
import json
import logging
import secrets
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Annotated, Any
from urllib.parse import parse_qs

import httpx
import numpy as np
from fastapi import Depends, FastAPI, Header, HTTPException, Request, WebSocket
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from starlette.websockets import WebSocketDisconnect

from miva_common.audio import Float32, float_to_pcm16, pcm16_to_float, resample
from miva_gateway.config import REPO, GatewayConfig
from miva_medivault.client import AppointmentBackend, HttpAppointmentBackend
from miva_orchestrator.agent_config import AgentConfig, load
from miva_orchestrator.llm_nlu import LLMExtractor, OpenAICompatLLM
from miva_orchestrator.voice.interfaces import STT, TTS
from miva_orchestrator.voice.session import VoiceSession
from miva_orchestrator.workflow import Workflow
from miva_telephony import exotel, plivo

log = logging.getLogger("miva.gateway")
SESSION_TTL_S = 1800


class NewTestCall(BaseModel):
    language: str = Field(default="hi", pattern="^(hi|en)$")
    caller_id: str | None = Field(default=None, max_length=20)


class TestTurn(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class Runtime:
    """Process-wide objects: backend client, agent config, optional models."""

    def __init__(
        self,
        cfg: GatewayConfig,
        backend: AppointmentBackend,
        agent: AgentConfig,
        stt: STT | None,
        tts: TTS | None,
        llm: OpenAICompatLLM | None,
        clock: Callable[[], dt.datetime] | None = None,
    ) -> None:
        self.cfg = cfg
        self.clock = clock
        self.backend = backend
        self.agent = agent
        self.stt = stt
        self.tts = tts
        self.llm = llm
        self.text_calls: dict[str, tuple[float, Workflow]] = {}
        self.doctors: list[dict[str, Any]] | None = None

    async def workflow(
        self, call_id: str, caller_id: str | None, language: str | None = None
    ) -> Workflow:
        agent = self.agent
        if language:
            agent = agent.model_copy(update={"default_language": language})
        extractor = None
        if self.llm is not None:
            if self.doctors is None:
                self.doctors = await self.backend.doctors()
            extractor = LLMExtractor(self.llm, self.doctors)
        return Workflow(
            self.backend, agent, call_id, caller_id, extractor=extractor, clock=self.clock
        )

    def sweep(self) -> None:
        now = time.monotonic()
        for k in [k for k, (t, _) in self.text_calls.items() if now - t > SESSION_TTL_S]:
            del self.text_calls[k]


def build_models(cfg: GatewayConfig) -> tuple[STT | None, TTS | None]:
    stt: STT | None = None
    tts: TTS | None = None
    if cfg.stt == "indicconformer":
        from miva_orchestrator.voice.providers import IndicConformerSTT

        if cfg.indicconformer_dir is None:
            raise ValueError("MIVA_INDICCONFORMER_DIR is required for MIVA_STT=indicconformer")
        stt = IndicConformerSTT(cfg.indicconformer_dir)
    if cfg.tts == "kokoro":
        from miva_orchestrator.voice.providers import KokoroTTS

        if cfg.kokoro_model is None or cfg.kokoro_voices is None:
            raise ValueError("MIVA_KOKORO_MODEL and MIVA_KOKORO_VOICES are required")
        tts = KokoroTTS(cfg.kokoro_model, cfg.kokoro_voices)
    return stt, tts


def create_app(
    cfg: GatewayConfig | None = None,
    *,
    backend_factory: Callable[[], AppointmentBackend] | None = None,
    stt: STT | None = None,
    tts: TTS | None = None,
    clock: Callable[[], dt.datetime] | None = None,
) -> FastAPI:
    cfg = cfg or GatewayConfig.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        clients: list[httpx.AsyncClient] = []
        if not hasattr(app.state, "rt"):
            client = httpx.AsyncClient(base_url=cfg.appointment_api_url)
            clients.append(client)
            backend = HttpAppointmentBackend(client, cfg.appointment_api_token)
            llm = None
            if cfg.llm_url:
                llm_client = httpx.AsyncClient(base_url=cfg.llm_url)
                clients.append(llm_client)
                llm = OpenAICompatLLM(llm_client, cfg.llm_model)
            m_stt, m_tts = build_models(cfg)
            app.state.rt = Runtime(cfg, backend, load(cfg.agent_config_path), m_stt, m_tts, llm)
        yield
        for c in clients:
            await c.aclose()

    app = FastAPI(title="MIVA gateway", version="0.1.0", lifespan=lifespan)
    if backend_factory is not None:
        app.state.rt = Runtime(
            cfg, backend_factory(), load(cfg.agent_config_path), stt, tts, None, clock
        )

    def rt(request: Request) -> Runtime:
        r: Runtime = request.app.state.rt
        return r

    def console_auth(request: Request, x_miva_key: Annotated[str | None, Header()] = None) -> None:
        if not x_miva_key or not hmac.compare_digest(x_miva_key, rt(request).cfg.console_key):
            raise HTTPException(401, "missing or wrong X-MIVA-Key")

    @app.get("/healthz")
    async def healthz(request: Request) -> dict[str, Any]:
        r = rt(request)
        return {
            "status": "ok",
            "stt": r.stt is not None,
            "tts": r.tts is not None,
            "llm": r.llm is not None,
        }

    @app.post("/v1/test-calls", dependencies=[Depends(console_auth)])
    async def new_test_call(body: NewTestCall, request: Request) -> dict[str, Any]:
        r = rt(request)
        r.sweep()
        call_id = "test-" + secrets.token_hex(6)
        wf = await r.workflow(call_id, body.caller_id, body.language)
        r.text_calls[call_id] = (time.monotonic(), wf)
        return {"call_id": call_id, "text": wf.greeting().text}

    @app.post("/v1/test-calls/{call_id}/turns", dependencies=[Depends(console_auth)])
    async def test_turn(call_id: str, body: TestTurn, request: Request) -> dict[str, Any]:
        r = rt(request)
        entry = r.text_calls.get(call_id)
        if entry is None:
            raise HTTPException(404, "unknown or expired test call")
        wf = entry[1]
        r.text_calls[call_id] = (time.monotonic(), wf)
        turn = await wf.handle(body.text)
        return {
            "text": turn.text,
            "end_call": turn.end_call,
            "transfer": None if turn.transfer is None else turn.transfer.reason,
            "backend_confirmed": turn.backend_confirmed,
            "summary": wf.summary(),
        }

    @app.get("/test-client")
    async def test_client() -> FileResponse:
        return FileResponse(REPO / "apps/web-test-client/index.html")

    @app.post("/telephony/plivo/answer")
    async def plivo_answer(request: Request) -> Response:
        url = f"{rt(request).cfg.public_wss_base}/telephony/plivo/stream"
        # Plivo posts application/x-www-form-urlencoded; parse it without python-multipart.
        form = parse_qs((await request.body()).decode("utf-8", "replace"))
        caller = "".join(ch for ch in (form.get("From") or [""])[0] if ch.isdigit())[:15]
        return Response(
            plivo.answer_xml(url, extra_headers={"from": caller}), media_type="application/xml"
        )

    async def run_carrier(
        ws: WebSocket, transport: plivo.PlivoTransport | exotel.ExotelTransport
    ) -> None:
        r: Runtime = ws.app.state.rt
        if r.stt is None or r.tts is None:
            await ws.close(code=1011, reason="voice models not configured")
            return
        session: VoiceSession | None = None
        try:
            while True:
                event, frames = transport.on_message(await ws.receive_text())
                if event == "start" and session is None:
                    call_id = (
                        getattr(transport, "call_id", None)
                        or getattr(transport, "call_sid", None)
                        or secrets.token_hex(6)
                    )
                    wf = await r.workflow(str(call_id), transport.caller)
                    session = VoiceSession(wf, r.stt, r.tts, transport)
                    await session.start()
                for f in frames:
                    if session is not None:
                        await session.push_audio(f)
                if event == "stop":
                    break
        except WebSocketDisconnect:
            pass
        finally:
            if session is not None:
                await session.close()  # logs the call summary even if the socket is gone

    @app.websocket("/telephony/plivo/stream")
    async def plivo_stream(ws: WebSocket) -> None:
        await ws.accept()
        await run_carrier(ws, plivo.PlivoTransport(_WS(ws)))

    @app.websocket("/telephony/exotel/stream")
    async def exotel_stream(ws: WebSocket) -> None:
        await ws.accept()
        rate = int(ws.query_params.get("sample-rate", "8000"))
        await run_carrier(ws, exotel.ExotelTransport(_WS(ws), sample_rate=rate))

    @app.websocket("/v1/browser-call")
    async def browser_call(ws: WebSocket) -> None:
        r: Runtime = ws.app.state.rt
        key = ws.query_params.get("key", "")
        if not hmac.compare_digest(key, r.cfg.console_key):
            await ws.close(code=4401)
            return
        await ws.accept()
        if r.stt is None or r.tts is None:
            await ws.send_text(
                json.dumps(
                    {
                        "type": "error",
                        "text": "voice models not configured on this server; use text mode",
                    }
                )
            )
            await ws.close()
            return
        transport = BrowserTransport(ws)
        lang = ws.query_params.get("lang", "hi")
        wf = await r.workflow(
            "web-" + secrets.token_hex(6), None, lang if lang in ("hi", "en") else None
        )
        session = VoiceSession(wf, r.stt, r.tts, transport)
        await session.start()
        try:
            while not session.closed:
                data = await ws.receive_bytes()
                audio = pcm16_to_float(data)
                for i in range(0, len(audio) - 319, 320):
                    await session.push_audio(audio[i : i + 320])
        except WebSocketDisconnect:
            pass
        finally:
            await session.close()

    return app


class _WS:
    """Adapts Starlette's WebSocket to the telephony ``WebSocketLike`` protocol."""

    def __init__(self, ws: WebSocket) -> None:
        self.ws = ws

    async def send_text(self, data: str) -> None:
        await self.ws.send_text(data)

    async def close(self, code: int = 1000) -> None:
        await self.ws.close(code=code)


class BrowserTransport:
    """Browser test client: JSON events plus binary PCM16 at 16 kHz."""

    def __init__(self, ws: WebSocket) -> None:
        self.ws = ws
        self.lock = asyncio.Lock()

    async def send_audio(self, audio: Float32, sample_rate: int) -> None:
        pcm = float_to_pcm16(resample(np.asarray(audio, dtype=np.float32), sample_rate, 16000))
        async with self.lock:
            await self.ws.send_bytes(pcm)

    async def clear(self) -> None:
        await self.send_event({"type": "clear"})

    async def hangup(self) -> None:
        await self.send_event({"type": "hangup"})

    async def transfer(self, target: str, summary: str) -> None:
        await self.send_event({"type": "transfer", "target": target, "summary": summary})

    async def send_event(self, event: dict[str, object]) -> None:
        async with self.lock:
            await self.ws.send_text(json.dumps(event, ensure_ascii=False, default=str))
