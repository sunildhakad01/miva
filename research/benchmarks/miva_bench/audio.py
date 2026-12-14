"""Audio helpers: simulate an Indian PSTN call leg (8 kHz, G.711 mu-law)."""

from __future__ import annotations

import numpy as np

MU = 255.0


def mulaw_encode(x: np.ndarray) -> np.ndarray:
    """Float [-1, 1] -> 8-bit mu-law codes (0..255)."""
    x = np.clip(x, -1.0, 1.0)
    y = np.sign(x) * np.log1p(MU * np.abs(x)) / np.log1p(MU)
    return np.round((y + 1) / 2 * MU).astype(np.uint8)


def mulaw_decode(codes: np.ndarray) -> np.ndarray:
    y = codes.astype(np.float64) / MU * 2 - 1
    return (np.sign(y) * ((1 + MU) ** np.abs(y) - 1) / MU).astype(np.float32)


def to_telephone(audio: np.ndarray, sr: int, out_sr: int = 16000) -> np.ndarray:
    """Band-limit to 8 kHz, mu-law round-trip, and return at ``out_sr``.

    Models expect 16 kHz input, so we resample back up after degrading.
    """
    from scipy.signal import resample_poly  # imported lazily: scipy is preinstalled on Colab/Kaggle

    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim > 1:
        audio = audio.mean(axis=-1 if audio.shape[-1] <= 2 else 0)
    narrow = resample_poly(audio, 8000, sr) if sr != 8000 else audio
    narrow = mulaw_decode(mulaw_encode(narrow))
    return resample_poly(narrow, out_sr, 8000).astype(np.float32)


def resample(audio: np.ndarray, sr: int, out_sr: int) -> np.ndarray:
    if sr == out_sr:
        return np.asarray(audio, dtype=np.float32)
    from scipy.signal import resample_poly

    return resample_poly(np.asarray(audio, dtype=np.float32), out_sr, sr).astype(np.float32)
