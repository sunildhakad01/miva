"""Model providers. Heavy imports are lazy so CI and mock mode never load GPU libraries.

Chosen stack (research/FINAL_MODEL_SELECTION.md, provisional): IndicConformer-600M STT,
Gemma 4 12B (Qwen3-8B backup) as LLM extractor, Kokoro-82M voice hf_alpha TTS.
"""

from __future__ import annotations

import asyncio
import re
from collections import deque
from collections.abc import AsyncIterator
from pathlib import Path

import numpy as np

from miva_common.audio import Float32

_SENTENCE = re.compile(r"(?<=[।.!?])\s+")


def split_sentences(text: str) -> list[str]:
    return [s for s in _SENTENCE.split(text.strip()) if s]


class IndicConformerSTT:
    """AI4Bharat IndicConformer-600M multilingual (MIT), ONNX, CTC decoding.

    ``model_dir`` is a local copy of ``ai4bharat/indic-conformer-600m-multilingual``
    (download with ``local_dir``; see research/benchmarks notes on HF cache symlinks).
    """

    def __init__(self, model_dir: Path, decoder: str = "ctc") -> None:
        import importlib.util

        import torch

        spec = importlib.util.spec_from_file_location(
            "indicconformer_model_onnx", model_dir / "model_onnx.py"
        )
        if spec is None or spec.loader is None:
            raise RuntimeError(f"model_onnx.py not found in {model_dir}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.model = mod.IndicASRModel(mod.IndicASRConfig(ts_folder=str(model_dir)))
        self.torch = torch
        self.decoder = decoder
        self.lock = asyncio.Lock()

    def _run(self, audio: Float32, language: str) -> str:
        wav = self.torch.from_numpy(audio).unsqueeze(0)
        out = self.model(wav, language, self.decoder)
        if isinstance(out, (list, tuple)):
            out = out[0]
        return str(out)

    async def transcribe(self, audio: Float32, language: str) -> str:
        # IndicConformer language codes: "hi" for Hindi; Hinglish is spoken Hindi with English
        # words and is decoded with "hi". English-only callers also use "hi" until an English
        # model is measured (open item in PILOT_READINESS.md).
        async with self.lock:
            return await asyncio.to_thread(self._run, audio, "hi")


class KokoroTTS:
    """Kokoro-82M (Apache-2.0) via kokoro-onnx; sentence-level streaming."""

    sample_rate = 24000

    def __init__(
        self, model_path: Path, voices_path: Path, voice: str = "hf_alpha", speed: float = 1.0
    ) -> None:
        import onnxruntime as ort
        from kokoro_onnx import Kokoro

        providers = [
            p
            for p in ("CUDAExecutionProvider", "CPUExecutionProvider")
            if p in ort.get_available_providers()
        ]
        session = ort.InferenceSession(str(model_path), providers=providers)
        self.kokoro = Kokoro.from_session(session, str(voices_path))
        self.voice = voice
        self.speed = speed
        self.lock = asyncio.Lock()

    def _synth(self, sentence: str, language: str) -> Float32:
        lang = "hi" if language == "hi" else "en-us"
        audio, sr = self.kokoro.create(sentence, voice=self.voice, speed=self.speed, lang=lang)
        self.sample_rate = int(sr)
        return np.asarray(audio, dtype=np.float32)

    async def stream(self, text: str, language: str) -> AsyncIterator[Float32]:
        for sentence in split_sentences(text):
            async with self.lock:
                chunk = await asyncio.to_thread(self._synth, sentence, language)
            yield chunk


class ScriptedSTT:
    """Test double: returns queued transcripts, one per caller turn."""

    def __init__(self, lines: list[str]) -> None:
        self.lines = deque(lines)
        self.heard: list[int] = []

    async def transcribe(self, audio: Float32, language: str) -> str:
        self.heard.append(len(audio))
        return self.lines.popleft() if self.lines else ""


class ToneTTS:
    """Test double: a short tone per sentence at 16 kHz (stands in for real speech)."""

    sample_rate = 16000

    def __init__(self, seconds_per_sentence: float = 0.4, delay: float = 0.0) -> None:
        self.seconds = seconds_per_sentence
        self.delay = delay

    async def stream(self, text: str, language: str) -> AsyncIterator[Float32]:
        for _ in split_sentences(text):
            if self.delay:
                await asyncio.sleep(self.delay)
            t = np.arange(int(self.sample_rate * self.seconds)) / self.sample_rate
            yield (0.2 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
