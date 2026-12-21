"""Audio helpers for the media path: PCM16 <-> float32, G.711 mu-law, resampling.

Pure NumPy so the gateway needs no native audio libraries. Python 3.13 removed ``audioop``.
"""

from __future__ import annotations

import math

import numpy as np
import numpy.typing as npt

Float32 = npt.NDArray[np.float32]

_BIAS = 0x84
_CLIP = 32635


def pcm16_to_float(data: bytes) -> Float32:
    return (np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768.0).astype(np.float32)


def float_to_pcm16(x: Float32) -> bytes:
    clipped = np.clip(x, -1.0, 1.0)
    return (clipped * 32767.0).astype("<i2").tobytes()


def mulaw_decode(data: bytes) -> Float32:
    u = ~np.frombuffer(data, dtype=np.uint8)
    sign = u & 0x80
    exponent = (u >> 4) & 0x07
    mantissa = u & 0x0F
    magnitude = (((mantissa.astype(np.int32) << 3) + _BIAS) << exponent) - _BIAS
    pcm = np.where(sign != 0, -magnitude, magnitude)
    return (pcm.astype(np.float32) / 32768.0).astype(np.float32)


def mulaw_encode(x: Float32) -> bytes:
    pcm = np.clip(np.round(x * 32768.0), -32768, 32767).astype(np.int32)
    sign = np.where(pcm < 0, 0x80, 0x00)
    mag = np.minimum(np.abs(pcm), _CLIP) + _BIAS
    exponent = np.floor(np.log2(mag)).astype(np.int32) - 7
    exponent = np.clip(exponent, 0, 7)
    mantissa = (mag >> (exponent + 3)) & 0x0F
    byte = ~(sign | (exponent << 4) | mantissa) & 0xFF
    out: bytes = byte.astype(np.uint8).tobytes()
    return out


def _lowpass(x: Float32, cutoff: float, taps: int = 63) -> Float32:
    """Windowed-sinc FIR low-pass; ``cutoff`` is a fraction of the sample rate (0..0.5)."""
    n = np.arange(taps) - (taps - 1) / 2
    h = 2 * cutoff * np.sinc(2 * cutoff * n) * np.hamming(taps)
    h /= h.sum()
    return np.convolve(x, h, mode="same").astype(np.float32)


def resample(x: Float32, src: int, dst: int) -> Float32:
    """Rational resampling via upsample, low-pass, downsample (fine for speech)."""
    if src == dst or len(x) == 0:
        return x.astype(np.float32)
    g = math.gcd(src, dst)
    up, down = dst // g, src // g
    y = np.zeros(len(x) * up, dtype=np.float32)
    y[::up] = x * up
    y = _lowpass(y, 0.5 / max(up, down))
    return y[::down].astype(np.float32)


def rms(x: Float32) -> float:
    return float(np.sqrt(np.mean(np.square(x)))) if len(x) else 0.0
