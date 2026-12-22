from __future__ import annotations

import numpy as np

from miva_common.audio import (
    float_to_pcm16,
    mulaw_decode,
    mulaw_encode,
    pcm16_to_float,
    resample,
    rms,
)


def _tone(freq: float, sr: int, seconds: float = 0.5) -> np.ndarray:
    t = np.arange(int(sr * seconds)) / sr
    return (0.5 * np.sin(2 * np.pi * freq * t)).astype(np.float32)


def test_mulaw_roundtrip_is_close() -> None:
    x = _tone(440, 8000)
    y = mulaw_decode(mulaw_encode(x))
    assert len(mulaw_encode(x)) == len(x)
    assert float(np.max(np.abs(x - y))) < 0.02


def test_mulaw_known_values() -> None:
    # G.711: 0xFF decodes to 0, 0x00 to the most negative value.
    assert mulaw_decode(bytes([0xFF]))[0] == 0.0
    assert mulaw_decode(bytes([0x00]))[0] < -0.9
    assert mulaw_encode(np.zeros(1, dtype=np.float32)) == bytes([0xFF])


def test_pcm16_roundtrip() -> None:
    x = _tone(300, 16000)
    assert np.allclose(pcm16_to_float(float_to_pcm16(x)), x, atol=1e-4)


def test_resample_keeps_tone_and_length() -> None:
    x = _tone(440, 24000)
    y = resample(x, 24000, 8000)
    assert len(y) == len(x) // 3
    assert abs(rms(y) - rms(x)) < 0.03
    up = resample(_tone(440, 8000), 8000, 16000)
    assert len(up) == 8000 and abs(rms(up) - 0.3535) < 0.03
