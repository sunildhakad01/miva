"""TTS speed (time to audio, real-time factor) and listening samples.

Engines:
  parler - ai4bharat/indic-parler-tts (Apache-2.0)
  kokoro - hexgrad/Kokoro-82M Hindi voices (Apache-2.0; needs Python <= 3.12 and espeak-ng)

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


class Kokoro:
    def __init__(self, voice: str = "hf_alpha"):
        from kokoro import KPipeline

        self.pipe = KPipeline(lang_code="h", repo_id="hexgrad/Kokoro-82M")
        self.voice, self.sr = voice, 24000
        self.first_chunk_s = None

    def __call__(self, text: str) -> np.ndarray:
        parts, t0, self.first_chunk_s = [], time.perf_counter(), None
        for _, _, audio in self.pipe(text, voice=self.voice):
            if self.first_chunk_s is None:
                self.first_chunk_s = time.perf_counter() - t0
            parts.append(np.asarray(audio, dtype=np.float32))
        return np.concatenate(parts) if parts else np.zeros(1, dtype=np.float32)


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
        first = getattr(eng, "first_chunk_s", None)
        rows.append({"i": i, "text": text, "synth_s": round(dt, 3), "audio_s": round(dur, 2),
                     "rtf": round(dt / max(dur, 1e-9), 3),
                     "first_audio_s": round(first, 3) if first is not None else round(dt, 3)})
        print(f"{i:02d} rtf={rows[-1]['rtf']:.2f} first_audio={rows[-1]['first_audio_s']:.2f}s  {text[:40]}")

    fa = sorted(r["first_audio_s"] for r in rows)
    summary = {
        "label": label,
        "sentences": len(rows),
        "rtf_mean": round(sum(r["rtf"] for r in rows) / len(rows), 3),
        "first_audio_p50_s": fa[len(fa) // 2],
        "first_audio_p95_s": fa[min(len(fa) - 1, int(0.95 * len(fa)))],
        "note": ("first_audio = whole-sentence synthesis time for non-streaming engines (parler); "
                 "kokoro reports its first chunk. One sentence at a time; not production concurrency."),
        "env": env_info.collect(("kokoro", "parler_tts")),
    }
    with open(out / "sentences.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "env"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
