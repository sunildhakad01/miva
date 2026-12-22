"""Starts the real gateway, and logs each LLM call and which device each speech model runs on.

The product swallows LLM errors and timeouts by design, so without this log a slow model would look
like a working one. Configure with the MIVA_* variables from docs/RUNBOOK.md, plus
MIVA_EVAL_LOG=<file.jsonl> for the log.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any

import onnxruntime as ort
import torch
import uvicorn

from miva_gateway import app as gateway
from miva_orchestrator.llm_nlu import OpenAICompatLLM
from miva_orchestrator.voice import providers
from miva_orchestrator.voice.session import VoiceSession

LOG = os.environ["MIVA_EVAL_LOG"]


def log(**row: Any) -> None:
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"t": time.time(), **row}, ensure_ascii=False) + "\n")


if os.environ.get("MIVA_EVAL_PRELOAD") == "1":
    ort.preload_dlls()

_complete = OpenAICompatLLM.complete


async def complete(self: OpenAICompatLLM, messages: list[dict[str, str]]) -> str:
    t0 = time.perf_counter()
    raw, error = "", None
    try:
        raw = await _complete(self, messages)
        return raw
    except Exception as exc:
        error = type(exc).__name__
        raise
    finally:
        log(
            kind="llm",
            ms=(time.perf_counter() - t0) * 1000,
            error=error,
            heard=messages[-1]["content"],
            raw=raw,
        )


OpenAICompatLLM.complete = complete  # type: ignore[method-assign]
_close = VoiceSession.close


async def close(self: VoiceSession) -> None:
    if not self.closed:  # the browser never gets this summary when the caller hangs up first
        log(kind="session", metrics=self.metrics.as_dict(), summary=self.workflow.summary())
    await _close(self)


VoiceSession.close = close  # type: ignore[method-assign]
_build = gateway.build_models


def build(cfg: Any) -> Any:
    stt, tts = _build(cfg)
    if isinstance(stt, providers.IndicConformerSTT):
        log(
            kind="device",
            model="stt_encoder",
            providers=stt.model.models["encoder"].get_providers(),
            torch_cuda=torch.cuda.is_available(),
        )
    if isinstance(tts, providers.KokoroTTS):
        log(kind="device", model="tts", providers=tts.kokoro.sess.get_providers())
    return stt, tts


gateway.build_models = build
if __name__ == "__main__":
    uvicorn.run(gateway.create_app(), host="127.0.0.1", port=8000, log_level="warning")
