import numpy as np

from miva_bench.audio import mulaw_decode, mulaw_encode, to_telephone


def test_mulaw_roundtrip_is_close():
    x = np.linspace(-1, 1, 1001, dtype=np.float32)
    y = mulaw_decode(mulaw_encode(x))
    assert np.max(np.abs(x - y)) < 0.04


def test_telephone_removes_high_frequencies_and_keeps_length():
    sr = 16000
    t = np.arange(sr) / sr
    low = np.sin(2 * np.pi * 300 * t).astype(np.float32) * 0.5
    high = np.sin(2 * np.pi * 6000 * t).astype(np.float32) * 0.5
    out_low, out_high = to_telephone(low, sr), to_telephone(high, sr)
    assert abs(len(out_low) - sr) <= 2
    assert np.std(out_low) > 0.2          # 300 Hz survives the 8 kHz leg
    assert np.std(out_high) < 0.05        # 6 kHz is above the 4 kHz Nyquist of the phone leg
