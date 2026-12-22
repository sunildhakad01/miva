"""TTS speed (time to audio, real-time factor) and listening samples.

Engines:
  parler - ai4bharat/indic-parler-tts (Apache-2.0)
  kokoro - Kokoro-82M Hindi voices via kokoro-onnx (Apache-2.0 weights, MIT runtime)

Each sentence is saved as a full-band WAV and an 8 kHz telephone version so listeners
can judge what a caller would actually hear.

Usage:
  python -m miva_bench.tts_eval --engine parler --speaker Divya --out results/tts
  python -m miva_bench.tts_eval --engine kokoro --voice hf_alpha --out results/tts
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from . import env_info
from .audio import to_telephone
from .stt_eval import _preload_cuda_libs

DATA = Path(__file__).resolve().parent.parent / "data"
PARLER_ID = "ai4bharat/indic-parler-tts"
PARLER_REV = "660bc53c64ae83150613264111708a0465211237"


def load_sentences(path: Path | None = None) -> list[str]:
    lines = (path or DATA / "tts_sentences.txt").read_text(encoding="utf-8").splitlines()
    return [ln.strip() for ln in lines if ln.strip() and not ln.startswith("#")]


class Parler:
    def __init__(self, speaker: str = "Divya"):
        import torch
        from parler_tts import ParlerTTSForConditionalGeneration
        from transformers import AutoTokenizer

        self.torch = torch
        self.dev = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = ParlerTTSForConditionalGeneration.from_pretrained(PARLER_ID, revision=PARLER_REV).to(self.dev)
        self.tok = AutoTokenizer.from_pretrained(PARLER_ID, revision=PARLER_REV)
        self.desc_tok = AutoTokenizer.from_pretrained(self.model.config.text_encoder._name_or_path)
        self.sr = self.model.config.sampling_rate
        self.description = (f"{speaker} speaks in a clear, friendly and moderately paced voice, "
                            "with very clear audio and no background noise.")

    def __call__(self, text: str) -> np.ndarray:
        d = self.desc_tok(self.description, return_tensors="pt").to(self.dev)
        p = self.tok(text, return_tensors="pt").to(self.dev)
        with self.torch.inference_mode():
            g = self.model.generate(input_ids=d.input_ids, attention_mask=d.attention_mask,
                                    prompt_input_ids=p.input_ids, prompt_attention_mask=p.attention_mask)
        return g.cpu().numpy().squeeze().astype(np.float32)


KOKORO_FILES = {  # kokoro-onnx release "model-files-v1.1" (Kokoro-82M v1.0 weights, Apache-2.0)
    "kokoro-v1.0.onnx": "beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a",
    "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
}
KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/"


def _fetch_kokoro_files(cache: Path) -> dict[str, Path]:
    """Download the pinned Kokoro ONNX files once and verify their SHA-256."""
    import hashlib
    import urllib.request

    cache.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, sha in KOKORO_FILES.items():
        path = cache / name
        if not path.exists():
            print(f"downloading {name} ...")
            urllib.request.urlretrieve(KOKORO_URL + name, path.with_suffix(".part"))
            path.with_suffix(".part").rename(path)
        h = hashlib.sha256(path.read_bytes()).hexdigest()
        if h != sha:
            path.unlink()
            raise RuntimeError(f"{name}: checksum mismatch ({h}); deleted, please retry")
        out[name] = path
    return out


class Kokoro:
    """Kokoro-82M via kokoro-onnx (works on Python 3.10-3.13; bundles espeak-ng for Hindi)."""

    def __init__(self, voice: str = "hf_alpha", cache: Path | None = None):
        import onnxruntime as ort
        from kokoro_onnx import Kokoro as _K

        _preload_cuda_libs()  # without this, onnxruntime-gpu misses torch's CUDA/cuDNN DLLs and uses the CPU
        files = _fetch_kokoro_files(cache or Path.home() / ".cache" / "miva" / "kokoro")
        providers = [p for p in ("CUDAExecutionProvider", "CPUExecutionProvider") if p in ort.get_available_providers()]
        sess = ort.InferenceSession(str(files["kokoro-v1.0.onnx"]), providers=providers)
        self.providers = sess.get_providers()
        self.k = _K.from_session(sess, str(files["voices-v1.0.bin"]))
        self.voice, self.sr = voice, 24000

    def __call__(self, text: str) -> np.ndarray:
        audio, sr = self.k.create(text, voice=self.voice, speed=1.0, lang="hi")
        self.sr = sr
        return np.asarray(audio, dtype=np.float32)


def main(argv=None):
    import soundfile as sf

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", choices=["parler", "kokoro"], required=True)
    ap.add_argument("--speaker", default="Divya", help="parler speaker (Hindi: Divya, Rohit, Aman, Rani)")
    ap.add_argument("--voice", default="hf_alpha", help="kokoro voice (hf_alpha, hf_beta, hm_omega, hm_psi)")
    ap.add_argument("--out", default="results/tts")
    a = ap.parse_args(argv)

    eng = Parler(a.speaker) if a.engine == "parler" else Kokoro(a.voice)
    label = f"parler-{a.speaker}" if a.engine == "parler" else f"kokoro-{a.voice}"
    out = Path(a.out) / label
    out.mkdir(parents=True, exist_ok=True)
    eng("नमस्ते")  # warm-up

    rows = []
    for i, text in enumerate(load_sentences()):
        t0 = time.perf_counter()
        wav = eng(text)
        dt = time.perf_counter() - t0
        dur = len(wav) / eng.sr
        sf.write(out / f"{i:02d}.wav", wav, eng.sr)
        sf.write(out / f"{i:02d}_phone8k.wav", to_telephone(wav, eng.sr, 8000), 8000)
        rows.append({"i": i, "text": text, "synth_s": round(dt, 3), "audio_s": round(dur, 2),
                     "rtf": round(dt / max(dur, 1e-9), 3),
                     "first_audio_s": round(dt, 3)})
        print(f"{i:02d} rtf={rows[-1]['rtf']:.2f} first_audio={rows[-1]['first_audio_s']:.2f}s  {text[:40]}")

    fa = sorted(r["first_audio_s"] for r in rows)
    summary = {
        "label": label,
        "sentences": len(rows),
        "rtf_mean": round(sum(r["rtf"] for r in rows) / len(rows), 3),
        "first_audio_p50_s": fa[len(fa) // 2],
        "first_audio_p95_s": fa[min(len(fa) - 1, int(0.95 * len(fa)))],
        "note": ("first_audio = whole-sentence synthesis time (no streaming in this test). "
                 "One sentence at a time; not production concurrency."),
        "providers": getattr(eng, "providers", None),
        "env": env_info.collect(("kokoro-onnx", "parler_tts")),
    }
    with open(out / "sentences.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "env"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
