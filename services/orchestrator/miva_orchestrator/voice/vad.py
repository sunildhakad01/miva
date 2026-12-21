"""Voice activity detection and end-of-turn segmentation.

``EnergyVAD`` is a dependency-free baseline used in tests and CPU mock mode. Production uses
Silero VAD (MIT) and, once measured on Hindi, Smart Turn v3 for semantic end-of-turn
(research/FINAL_MODEL_SELECTION.md). Both plug in through ``SpeechDetector``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol

import numpy as np

from miva_common.audio import Float32, rms


class SpeechDetector(Protocol):
    def is_speech(self, frame: Float32) -> bool: ...


class EnergyVAD:
    """Speech when frame RMS is well above a slowly adapting noise floor."""

    def __init__(self, ratio: float = 3.0, min_rms: float = 0.01) -> None:
        self.ratio = ratio
        self.min_rms = min_rms
        self.noise = 0.003

    def is_speech(self, frame: Float32) -> bool:
        level = rms(frame)
        speech = level > max(self.min_rms, self.noise * self.ratio)
        if not speech:
            self.noise = 0.95 * self.noise + 0.05 * level
        return speech


class SileroVAD:
    """Silero VAD v5 ONNX (MIT). Needs ``onnxruntime`` and the model file on the GPU/CPU host."""

    def __init__(self, model_path: str, threshold: float = 0.5, sample_rate: int = 16000) -> None:
        import onnxruntime as ort

        self.session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
        self.threshold = threshold
        self.sr = np.array(sample_rate, dtype=np.int64)
        self.state = np.zeros((2, 1, 128), dtype=np.float32)
        self.context = np.zeros(64, dtype=np.float32)
        self.buffer = np.zeros(0, dtype=np.float32)
        self.last = False

    def is_speech(self, frame: Float32) -> bool:
        # Silero v5 takes 512-sample windows at 16 kHz with a 64-sample context.
        self.buffer = np.concatenate([self.buffer, frame])
        while len(self.buffer) >= 512:
            window, self.buffer = self.buffer[:512], self.buffer[512:]
            x = np.concatenate([self.context, window])[None, :].astype(np.float32)
            out, self.state = self.session.run(
                None, {"input": x, "state": self.state, "sr": self.sr}
            )
            self.context = window[-64:]
            self.last = float(out[0][0]) >= self.threshold
        return self.last


class TurnEvent(StrEnum):
    NONE = "none"
    SPEECH_START = "speech_start"
    TURN_END = "turn_end"


@dataclass
class TurnSegmenter:
    """Turns per-frame speech flags into speech-start and end-of-turn events."""

    detector: SpeechDetector
    frame_ms: int = 20
    start_ms: int = 60
    end_silence_ms: int = 600
    max_turn_ms: int = 15000
    _speech_run: int = 0
    _silence_run: int = 0
    _in_speech: bool = False
    _audio: list[Float32] = field(default_factory=list)
    _pre: list[Float32] = field(default_factory=list)

    def push(self, frame: Float32) -> TurnEvent:
        speech = self.detector.is_speech(frame)
        if not self._in_speech:
            self._pre = [*self._pre, frame][-10:]  # keep ~200 ms before speech onset
            self._speech_run = self._speech_run + 1 if speech else 0
            if self._speech_run * self.frame_ms >= self.start_ms:
                self._in_speech = True
                self._audio = list(self._pre)
                self._silence_run = 0
                return TurnEvent.SPEECH_START
            return TurnEvent.NONE
        self._audio.append(frame)
        self._silence_run = 0 if speech else self._silence_run + 1
        too_long = len(self._audio) * self.frame_ms >= self.max_turn_ms
        if self._silence_run * self.frame_ms >= self.end_silence_ms or too_long:
            self._in_speech = False
            self._speech_run = 0
            return TurnEvent.TURN_END
        return TurnEvent.NONE

    def take_audio(self) -> Float32:
        audio = np.concatenate(self._audio) if self._audio else np.zeros(0, dtype=np.float32)
        self._audio, self._pre = [], []
        return audio.astype(np.float32)
