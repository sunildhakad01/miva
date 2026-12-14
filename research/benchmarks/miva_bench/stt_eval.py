"""Speech-to-text accuracy (WER/CER) and speed on Hindi audio, clean and telephone-degraded.

Data sources:
  indicvoices  - ai4bharat/IndicVoices, Hindi "valid" split (gated: accept terms on Hugging Face, then log in).
  folder       - your own consented recordings: <dir>/*.wav with matching <dir>/*.txt transcripts.

Engines:
  indicconformer - ai4bharat/indic-conformer-600m-multilingual (ctc or rnnt decoder)
  whisper        - faster-whisper (default large-v3-turbo)

Usage:
  python -m miva_bench.stt_eval --engine indicconformer --decoder ctc --n 200 --telephone --out results/stt
  python -m miva_bench.stt_eval --engine whisper --n 200 --telephone --out results/stt
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from . import env_info
from .audio import resample, to_telephone
from .text_norm import corpus_rates, error_counts

# Pinned so the remote code we execute (trust_remote_code) is the revision we reviewed.
INDICCONFORMER_ID = "ai4bharat/indic-conformer-600m-multilingual"
INDICCONFORMER_REV = "2a77d305038dfc502fd9464e7d028b90381976cb"


def iter_indicvoices(n: int, language: str = "hindi", split: str = "valid"):
    from datasets import load_dataset

    ds = load_dataset("ai4bharat/IndicVoices", language, split=split, streaming=True)
    k = 0
    for ex in ds:
        audio = ex.get("audio") or ex.get("audio_filepath")
        text = ex.get("text") or ex.get("normalized") or ex.get("verbatim") or ex.get("transcript")
        if not audio or not text:
            continue
        if isinstance(audio, dict):
            arr, sr = np.asarray(audio["array"], dtype=np.float32), int(audio["sampling_rate"])
        else:  # newer datasets versions may return a decoder object
            s = audio.get_all_samples()
            arr, sr = s.data.mean(0).numpy().astype(np.float32), int(s.sample_rate)
        yield f"iv_{k:05d}", arr, sr, text
        k += 1
        if k >= n:
            break


def iter_folder(path: str, n: int):
    import soundfile as sf

    for i, wav in enumerate(sorted(Path(path).glob("*.wav"))):
        if i >= n:
            break
        txt = wav.with_suffix(".txt")
        if not txt.exists():
            continue
        arr, sr = sf.read(wav, dtype="float32", always_2d=False)
        if arr.ndim > 1:
            arr = arr.mean(axis=1)
        yield wav.stem, arr, sr, txt.read_text(encoding="utf-8").strip()


class IndicConformer:
    def __init__(self, decoder: str = "ctc", language: str = "hi"):
        import torch
        from transformers import AutoModel

        self.torch, self.decoder, self.language = torch, decoder, language
        self.model = AutoModel.from_pretrained(INDICCONFORMER_ID, revision=INDICCONFORMER_REV, trust_remote_code=True)
        if torch.cuda.is_available() and hasattr(self.model, "to"):
            try:
                self.model = self.model.to("cuda")
            except Exception:
                pass  # ONNX-backed wrapper picks its own execution provider

    def __call__(self, audio16k: np.ndarray) -> str:
        wav = self.torch.from_numpy(audio16k).unsqueeze(0)
        out = self.model(wav, self.language, self.decoder)
        return out if isinstance(out, str) else str(out[0] if isinstance(out, (list, tuple)) else out)


class Whisper:
    def __init__(self, size: str = "large-v3-turbo", language: str = "hi", gpu_compute_type: str = "float16"):
        import torch
        from faster_whisper import WhisperModel

        cuda = torch.cuda.is_available()
        self.language = language
        self.model = WhisperModel(size, device="cuda" if cuda else "cpu", compute_type=gpu_compute_type if cuda else "int8")

    def __call__(self, audio16k: np.ndarray) -> str:
        segs, _ = self.model.transcribe(audio16k, language=self.language, beam_size=1, vad_filter=False,
                                        condition_on_previous_text=False)
        return " ".join(s.text.strip() for s in segs)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", choices=["indicconformer", "whisper"], required=True)
    ap.add_argument("--decoder", choices=["ctc", "rnnt"], default="ctc")
    ap.add_argument("--whisper-size", default="large-v3-turbo")
    ap.add_argument("--source", choices=["indicvoices", "folder"], default="indicvoices")
    ap.add_argument("--folder", help="with --source folder: directory of wav+txt pairs")
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--telephone", action="store_true", help="also score on 8 kHz mu-law degraded audio")
    ap.add_argument("--out", default="results/stt")
    a = ap.parse_args(argv)

    eng = IndicConformer(a.decoder) if a.engine == "indicconformer" else Whisper(a.whisper_size)
    label = f"{a.engine}-{a.decoder}" if a.engine == "indicconformer" else f"whisper-{a.whisper_size}"
    label += f"_{a.source}"
    src = iter_indicvoices(a.n) if a.source == "indicvoices" else iter_folder(a.folder, a.n)
    conds = ["clean", "telephone"] if a.telephone else ["clean"]

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows, counts = [], {c: [] for c in conds}
    audio_s, proc_s = {c: 0.0 for c in conds}, {c: 0.0 for c in conds}
    first = True
    for uid, arr, sr, ref in src:
        a16 = resample(arr, sr, 16000)
        if first:  # warm-up: exclude model/kernel load from timings
            eng(a16[:16000])
            first = False
        for c in conds:
            x = a16 if c == "clean" else to_telephone(arr, sr, 16000)
            t0 = time.perf_counter()
            hyp = eng(x)
            dt = time.perf_counter() - t0
            ec = error_counts(ref, hyp)
            counts[c].append(ec)
            audio_s[c] += len(x) / 16000
            proc_s[c] += dt
            rows.append({"id": uid, "condition": c, "ref": ref, "hyp": hyp, "seconds": round(dt, 3),
                         "audio_seconds": round(len(x) / 16000, 2), **ec})
        print(f"{uid}: {rows[-1]['hyp'][:60]}")

    summary = {"label": label, "env": env_info.collect(("datasets",)),
               "note": "One utterance at a time; RTF is not production concurrency."}
    for c in conds:
        summary[c] = {**corpus_rates(counts[c]), "rtf": proc_s[c] / max(audio_s[c], 1e-9),
                      "audio_minutes": round(audio_s[c] / 60, 1)}
    with open(out / f"{label}_utts.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (out / f"{label}_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "env"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
