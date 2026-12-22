"""Speech-to-text accuracy (WER/CER) and speed on Hindi audio, clean and telephone-degraded.

Data sources:
  indicvoices  - ai4bharat/IndicVoices, Hindi "valid" split (gated: accept terms on Hugging Face, then log in).
  folder       - your own consented recordings: <dir>/*.wav with matching <dir>/*.txt transcripts.

Engines:
  indicconformer - ai4bharat/indic-conformer-600m-multilingual (ctc or rnnt decoder)
  whisper        - faster-whisper / CTranslate2 (default large-v3-turbo; needs CUDA 12 libs for GPU)
  whisper-hf     - same Whisper weights through transformers on the installed torch (used on Colab)

Usage:
  python -m miva_bench.stt_eval --engine indicconformer --decoder ctc --n 200 --telephone --out results/stt
  python -m miva_bench.stt_eval --engine whisper-hf --n 200 --telephone --out results/stt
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


def _decode_audio(value) -> tuple[np.ndarray, int]:
    """Decode an undecoded datasets Audio value ({"bytes", "path"}) with soundfile.

    Avoids datasets' own decoder, which needs torchcodec/ffmpeg builds matched to torch.
    """
    import io

    import soundfile as sf

    data = value.get("bytes") if isinstance(value, dict) else None
    src = io.BytesIO(data) if data else value["path"]
    arr, sr = sf.read(src, dtype="float32", always_2d=False)
    if arr.ndim > 1:
        arr = arr.mean(axis=1)
    return arr, int(sr)


def iter_indicvoices(n: int, language: str = "hindi", split: str = "valid"):
    from datasets import Audio, load_dataset

    ds = load_dataset("ai4bharat/IndicVoices", language, split=split, streaming=True)
    yield from iter_hf_dataset(ds, n, prefix="iv")


def iter_hf_dataset(ds, n: int, prefix: str = "utt"):
    from datasets import Audio

    feats = ds.features or {}
    audio_cols = [k for k, v in feats.items() if isinstance(v, Audio)] or ["audio"]
    for col in audio_cols:
        ds = ds.cast_column(col, Audio(decode=False))
    k = 0
    for ex in ds:
        audio = ex.get(audio_cols[0])
        text = ex.get("text") or ex.get("normalized") or ex.get("verbatim") or ex.get("transcript")
        if not audio or not text:
            continue
        arr, sr = _decode_audio(audio)
        yield f"{prefix}_{k:05d}", arr, sr, text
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


def _preload_cuda_libs():
    """Let onnxruntime find CUDA/cuDNN libraries installed by pip (e.g. torch's). Harmless if absent."""
    try:
        import onnxruntime as ort

        if hasattr(ort, "preload_dlls"):
            ort.preload_dlls()
    except Exception as e:  # GPU is optional; the model falls back to CPU
        print("note: could not preload CUDA libraries for onnxruntime:", e)


def _indicconformer_local_dir() -> Path:
    """Download the pinned model as real files (not Hugging Face cache symlinks).

    onnxruntime >= 1.24 refuses ONNX external-data files that resolve outside the model's
    folder, which is what the cache's symlinks into blobs/ look like
    ("External data path ... escapes model directory").
    """
    from huggingface_hub import snapshot_download

    local = Path.home() / ".cache" / "miva" / f"indic-conformer-600m-{INDICCONFORMER_REV[:10]}"
    snapshot_download(INDICCONFORMER_ID, revision=INDICCONFORMER_REV, local_dir=str(local))
    return local


class IndicConformer:
    def __init__(self, decoder: str = "ctc", language: str = "hi"):
        import torch

        self.torch, self.decoder, self.language = torch, decoder, language
        _preload_cuda_libs()
        local = _indicconformer_local_dir()
        try:
            # Same as the repo's own from_pretrained (model_onnx.py): cls(IndicASRConfig(ts_folder=<repo dir>)).
            import importlib.util

            spec = importlib.util.spec_from_file_location("indicconformer_model_onnx", local / "model_onnx.py")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self.model = mod.IndicASRModel(mod.IndicASRConfig(ts_folder=str(local)))
        except Exception as e:
            print("note: direct load failed, trying AutoModel on the local copy:", e)
            from transformers import AutoModel

            self.model = AutoModel.from_pretrained(str(local), trust_remote_code=True)
        self.providers = sorted({p for m in getattr(self.model, "models", {}).values()
                                 if hasattr(m, "get_providers") for p in m.get_providers()})
        print("IndicConformer onnxruntime providers:", self.providers or "unknown")

    def __call__(self, audio16k: np.ndarray) -> str:
        wav = self.torch.from_numpy(audio16k).unsqueeze(0)
        out = self.model(wav, self.language, self.decoder)
        return out if isinstance(out, str) else str(out[0] if isinstance(out, (list, tuple)) else out)


class WhisperHF:
    """Whisper through transformers on the notebook's own (CUDA-matched) torch.

    Used in Colab/Kaggle because faster-whisper's CTranslate2 needs CUDA 12 libraries
    that newer Colab images may not have.
    """

    def __init__(self, model_id: str = "openai/whisper-large-v3-turbo", language: str = "hindi",
                 fallback: bool = False):
        import torch
        from transformers import pipeline

        cuda = torch.cuda.is_available()
        dtype = torch.float16 if cuda else torch.float32
        try:
            self.pipe = pipeline("automatic-speech-recognition", model=model_id, dtype=dtype, device=0 if cuda else -1)
        except TypeError:  # older transformers
            self.pipe = pipeline("automatic-speech-recognition", model=model_id, torch_dtype=dtype, device=0 if cuda else -1)
        self.kw = {"language": language, "task": "transcribe"}
        self.call_kw = {"chunk_length_s": 30}
        if fallback:
            # OpenAI's standard decoding: retry at a higher temperature when the output is repetitive or
            # unlikely. Plain greedy decoding can loop ("kar do kar do ...") on very short clips.
            # These checks only run without chunk_length_s; timestamps are needed for clips over 30 s.
            self.call_kw = {"return_timestamps": True}
            self.kw.update(temperature=(0.0, 0.2, 0.4, 0.6, 0.8, 1.0), compression_ratio_threshold=1.35,
                           logprob_threshold=-1.0, no_speech_threshold=0.6, condition_on_prev_tokens=False)
        self.providers = ["torch-cuda" if cuda else "torch-cpu"]

    def __call__(self, audio16k: np.ndarray) -> str:
        out = self.pipe({"raw": audio16k, "sampling_rate": 16000}, generate_kwargs=dict(self.kw), **self.call_kw)
        return out["text"].strip()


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
    ap.add_argument("--engine", choices=["indicconformer", "whisper", "whisper-hf"], required=True,
                    help="whisper = faster-whisper (CTranslate2); whisper-hf = transformers on torch")
    ap.add_argument("--decoder", choices=["ctc", "rnnt"], default="ctc")
    ap.add_argument("--whisper-size", default="large-v3-turbo")
    ap.add_argument("--whisper-fallback", action="store_true",
                    help="whisper-hf only: standard temperature-fallback decoding (guards against repeat loops)")
    ap.add_argument("--source", choices=["indicvoices", "folder"], default="indicvoices")
    ap.add_argument("--folder", help="with --source folder: directory of wav+txt pairs")
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--telephone", action="store_true", help="also score on 8 kHz mu-law degraded audio")
    ap.add_argument("--out", default="results/stt")
    a = ap.parse_args(argv)

    if a.engine == "indicconformer":
        eng, label = IndicConformer(a.decoder), f"indicconformer-{a.decoder}"
    elif a.engine == "whisper-hf":
        eng = WhisperHF(f"openai/whisper-{a.whisper_size}", fallback=a.whisper_fallback)
        label = f"whisper-hf-{a.whisper_size}" + ("-fallback" if a.whisper_fallback else "")
    else:
        eng, label = Whisper(a.whisper_size), f"whisper-{a.whisper_size}"
    label += f"_{a.source}"
    src = iter_indicvoices(a.n) if a.source == "indicvoices" else iter_folder(a.folder, a.n)
    conds = ["clean", "telephone"] if a.telephone else ["clean"]

    if a.engine == "whisper-hf" and a.whisper_fallback:
        import torch

        torch.manual_seed(0)  # fallback retries sample, so fix the seed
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

    summary = {"label": label, "providers": getattr(eng, "providers", None),
               "env": env_info.collect(("datasets", "huggingface-hub")),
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
