"""Generates the three Colab/Kaggle notebooks. Edit here, then run: python notebooks/make_notebooks.py"""
import json
from pathlib import Path

BRANCH = "claude/project-thread-cop1pa"
HERE = Path(__file__).resolve().parent


def md(s):
    return {"cell_type": "markdown", "metadata": {}, "source": s.strip("\n").splitlines(keepends=True)}


def code(s):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n").splitlines(keepends=True)}


SETUP = f'''
# 1. Get the MIVA benchmark code (public repo). Re-running this cell pulls the latest fixes.
import os, sys
BRANCH = "{BRANCH}"   # change to "main" once the research PR is merged
base = "/kaggle/working" if os.path.isdir("/kaggle/working") else "/content"
os.chdir(base)
if not os.path.isdir("miva"):
    !git clone --depth 1 -b $BRANCH https://github.com/sunildhakad01/miva.git
else:
    !git -C miva pull --ff-only
os.chdir(f"{{base}}/miva/research/benchmarks")
print("Python", sys.version.split()[0])
!nvidia-smi --query-gpu=name,memory.total --format=csv
# Keep the notebook's own CUDA-matched torch: every pip install below uses this as a constraint.
!pip freeze | grep -iE '^(torch|torchaudio|torchvision)==' > /tmp/keep-torch.txt; cat /tmp/keep-torch.txt
'''

LOGIN = '''
# 2. Log in to Hugging Face (needed for gated models/datasets).
# Colab: add a secret named HF_TOKEN (key icon on the left). Kaggle: Add-ons > Secrets > HF_TOKEN.
# If no secret is found, a login box appears: follow its link and enter the code.
tok = None
try:
    from google.colab import userdata; tok = userdata.get("HF_TOKEN")
except Exception:
    pass
if not tok:
    try:
        from kaggle_secrets import UserSecretsClient; tok = UserSecretsClient().get_secret("HF_TOKEN")
    except Exception:
        pass
from huggingface_hub import login
login(token=tok) if tok else login()
'''


def SAVE(name):
    return f'''
# Last step: download the results and send the zip back (attach it in the MIVA project chat).
import shutil, os
os.makedirs("results", exist_ok=True)
if not any(os.scandir("results")):
    print("No results were produced: an earlier cell failed.")
    print("Scroll up to the FIRST red error and send a screenshot of it in the MIVA project chat.")
else:
    dest = "/kaggle/working" if os.path.isdir("/kaggle/working") else "/content"
    zip_path = shutil.make_archive(f"{{dest}}/miva_results_{name}", "zip", "results")
    print("Saved", zip_path)
    try:
        from google.colab import files; files.download(zip_path)
    except Exception:
        print("On Kaggle: open the Output panel on the right and download", os.path.basename(zip_path))
'''


NBS = {
    "01_stt_accuracy.ipynb": [
        md("""# MIVA 01: Hindi speech-to-text accuracy (free T4 GPU)

**What this does:** transcribes 200 Hindi clips from AI4Bharat IndicVoices with two models
(IndicConformer and Whisper large-v3-turbo), on clean audio and on simulated phone-line audio
(8 kHz), and reports word error rate (WER). Lower is better.

**Before you start (one time):**
1. On huggingface.co, open `ai4bharat/IndicVoices` and `ai4bharat/indic-conformer-600m-multilingual`
   and click **Agree / Request access** on both (approval is automatic).
2. Log in to Hugging Face when the notebook asks (or add a secret named `HF_TOKEN`).
3. Colab: *Runtime > Change runtime type > T4 GPU*. Kaggle: *Settings > Accelerator > GPU T4*, and turn **Internet on**.

Then run every cell top to bottom (*Runtime > Run all*). Takes roughly 30-60 minutes.

These are accuracy checks. Speed numbers from a T4 are **not** the production calls-per-GPU figure."""),
        code(SETUP), code(LOGIN),
        code('''!pip install -q -c /tmp/keep-torch.txt -r requirements-stt.txt
# Check the install worked before the long runs start
import importlib
for m in ("onnxruntime", "soundfile", "huggingface_hub"):
    importlib.import_module(m)
import onnxruntime; print("OK. onnxruntime providers:", onnxruntime.get_available_providers())'''),
        md("""## IndicConformer (AI4Bharat, MIT)
This model runs code from its Hugging Face repo, pinned to a fixed revision. It runs on the GPU if
Colab's CUDA libraries match onnxruntime, otherwise on the CPU (slower, same accuracy). Red lines
like *Failed to load libcublasLt.so.12* just mean it fell back to the CPU; the run continues.
The printed "providers" line says which one was used."""),
        code("!python -m miva_bench.stt_eval --engine indicconformer --decoder ctc --n 200 --telephone --out results/stt"),
        md("## Whisper large-v3-turbo (OpenAI, MIT)\nRuns through transformers on Colab's own PyTorch GPU build."),
        code("!python -m miva_bench.stt_eval --engine whisper-hf --whisper-fallback --n 200 --telephone --out results/stt"),
        md("## Optional: your own Hinglish recordings\nUpload a folder `my_clips/` with `name.wav` + `name.txt` (what was said) pairs, recorded with consent. No patient data."),
        code("# !python -m miva_bench.stt_eval --engine indicconformer --source folder --folder my_clips --telephone --out results/stt\n# !python -m miva_bench.stt_eval --engine whisper-hf --whisper-fallback --source folder --folder my_clips --telephone --out results/stt"),
        code(SAVE("stt")),
    ],
    "02_llm_toolcalling.ipynb": [
        md("""# MIVA 02: LLM appointment tool-calling accuracy (free T4 GPU)

**What this does:** runs 21 scripted clinic-call turns (Hindi, English, Hinglish) through small
open LLMs and checks whether each one calls the right tool with the right details, and never
says "booked" before the clinic system confirms. Pass rate: higher is better.

**Before you start:** Colab *Runtime > Change runtime type > T4 GPU* (Kaggle: GPU T4, Internet on).
A Hugging Face login is optional here (models below are not gated). Run all cells. About 20-40 minutes.

Timings here are one request at a time on a T4, **not** production calls-per-GPU."""),
        code(SETUP),
        code("!pip install -q -c /tmp/keep-torch.txt -r requirements-llm.txt\nimport transformers; print('transformers', transformers.__version__)"),
        md("## Models\nEach fits a 16 GB T4 in fp16. Add more IDs to the list if you like (e.g. a small Gemma 4 model)."),
        code('''MODELS = [
    "Qwen/Qwen3-4B-Instruct-2507",
    "Qwen/Qwen3.5-4B",          # newer architecture; skipped if it fails to load
]
import subprocess
for m in MODELS:
    print("=" * 20, m)
    r = subprocess.run(["python", "-m", "miva_bench.llm_eval", "--backend", "hf", "--model", m, "--out", "results/llm"])
    if r.returncode:
        print("FAILED to run", m, "(see error above); continuing")'''),
        code('''import json, glob
for f in sorted(glob.glob("results/llm/*_summary.json")):
    s = json.load(open(f))
    print(f"{s['label']:<40} pass={s['pass']:.0%}  json={s['json_ok']:.0%}  false_confirmations={s['false_confirmations']}  ttft_p50={s['ttft_p50_s']:.2f}s")'''),
        code(SAVE("llm")),
    ],
    "03_tts_samples.ipynb": [
        md("""# MIVA 03: Hindi voice samples and speed (free T4 GPU)

**What this does:** speaks 18 clinic phrases (Hindi, Hinglish, English) with Kokoro and
Indic Parler-TTS, saves each as a normal WAV and as an 8 kHz phone-quality WAV, and measures speed.

**Please listen** to the `_phone8k.wav` files: that is what callers hear. Note which voice sounds
most natural and which mispronounce numbers, times or English words.

**Before you start:** open `ai4bharat/indic-parler-tts` on huggingface.co and click **Agree**.
Colab: *T4 GPU* runtime (Kaggle: GPU T4, Internet on). Run all. About 20-30 minutes.

Kokoro runs first. Parler-TTS installs an older `transformers`, so it runs last; if it fails,
the Kokoro results are still saved."""),
        code(SETUP), code(LOGIN),
        md("## Kokoro-82M Hindi voices (Apache-2.0, via kokoro-onnx)"),
        code('''!pip install -q -c /tmp/keep-torch.txt -r requirements-tts-kokoro.txt
# swap the CPU onnxruntime that kokoro-onnx pulls in for the GPU build of the same module
!pip uninstall -q -y onnxruntime && pip install -q onnxruntime-gpu==1.24.1
!python -m miva_bench.tts_eval --engine kokoro --voice hf_alpha --out results/tts
!python -m miva_bench.tts_eval --engine kokoro --voice hm_omega --out results/tts'''),
        md("## Indic Parler-TTS (AI4Bharat, Apache-2.0)"),
        code('''!pip install -q -c /tmp/keep-torch.txt -r requirements-tts-parler.txt
!python -m miva_bench.tts_eval --engine parler --speaker Divya --out results/tts
!python -m miva_bench.tts_eval --engine parler --speaker Rohit --out results/tts'''),
        md("## Listen here"),
        code('''from IPython.display import Audio, display
import glob, os
for d in sorted(glob.glob("results/tts/*")):
    for f in [f"{d}/03_phone8k.wav", f"{d}/10_phone8k.wav"]:
        if os.path.exists(f):
            print(f); display(Audio(f))'''),
        code(SAVE("tts")),
    ],
}

META = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python"}, "accelerator": "GPU", "colab": {"gpuType": "T4"}}

if __name__ == "__main__":
    for name, cells in NBS.items():
        nb = {"cells": cells, "metadata": META, "nbformat": 4, "nbformat_minor": 5}
        (HERE / name).write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("wrote", name)
