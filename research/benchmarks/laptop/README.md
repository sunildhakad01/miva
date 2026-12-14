# Run one MIVA test call on your laptop

Talk to a Hindi/Hinglish clinic assistant on your own computer, for free. Tested setup target:
a laptop with an **NVIDIA RTX 4050 (6 GB)**. Everything runs locally; the "clinic" is a fake
in-memory backend, so no real bookings or patient data are involved.

> Timings you see are for one call on a laptop. They do **not** tell us how many calls a
> production GPU can carry; that needs the short paid L4 run.

## What runs where (approximate VRAM)

| Stage | Model | Approx. GPU memory |
|---|---|---|
| Speech-to-text | Whisper large-v3-turbo via transformers, fp16 (or IndicConformer on CPU) | ~1.6 GB |
| LLM | Qwen3-4B, 4-bit GGUF, in llama.cpp server | ~3 GB |
| Text-to-speech | Kokoro-82M Hindi voice on CPU via kokoro-onnx (or Indic Parler-TTS on GPU) | 0 GB (Parler ~2 GB) |

(Memory figures are rough planning estimates, not measurements.)

## One-time setup (Windows)

1. **NVIDIA driver**: update from nvidia.com (GeForce Experience / NVIDIA App is fine).
2. **Python 3.12 or 3.13** from python.org (tick "Add Python to PATH").
3. **Git** from git-scm.com.
4. Open **PowerShell** and run:

   ```powershell
   git clone -b claude/project-thread-cop1pa https://github.com/sunildhakad01/miva.git
   cd miva\research\benchmarks
   python -m venv .venv
   .venv\Scripts\activate
   # PyTorch with CUDA: copy the exact command for your CUDA version from https://pytorch.org/get-started/locally/
   pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu126
   pip install -r laptop\requirements-laptop.txt
   ```

5. **llama.cpp server** (runs the LLM): download the latest Windows CUDA build
   (`llama-*-bin-win-cuda-*-x64.zip`) from the official releases page
   https://github.com/ggml-org/llama.cpp/releases and unzip it, e.g. to `C:\llama`.

## Each time you test

**Window 1 — start the LLM** (first run downloads ~2.5 GB):

```powershell
C:\llama\llama-server.exe -hf Qwen/Qwen3-4B-GGUF:Q4_K_M --jinja --reasoning-budget 0 -c 4096 -ngl 99 --port 8080
```

Wait until it prints that the server is listening on port 8080.

**Window 2 — start the call:**

```powershell
cd miva\research\benchmarks
.venv\Scripts\activate
python laptop\local_voice_loop.py
```

Press **Enter**, speak (e.g. *"Mujhe kal skin specialist ka appointment chahiye"*), press **Enter**
again. Asha answers out loud and the console shows how long speech-to-text, the LLM and
text-to-speech each took. Close with Ctrl+C.

Options:

- `--stt indicconformer` to use AI4Bharat's Indian-language model (first accept its terms on
  huggingface.co and run `hf auth login`; also `pip install onnx==1.23.2`).
  It runs on the CPU build of onnxruntime that Kokoro installs; that is fine for one test call.
- `--tts parler` to use Indic Parler-TTS (needs `pip install transformers==4.46.1 "git+https://github.com/huggingface/parler-tts.git@d108732cd57788ec86bc857d99a6cabd66663d68"`; slower, ~2 GB more VRAM).

## If something goes wrong

- *CUDA out of memory*: close other GPU apps (games, browsers with hardware acceleration), or
  run llama-server with `-ngl 20` to keep part of the LLM on the CPU.
- *No sound / mic*: check Windows sound settings; `python -m sounddevice` lists devices.
- *First run is slow*: Kokoro downloads ~350 MB of model files once (checksum-verified) into
  your user folder under `.cache\miva\kokoro`.

Please share the console output (copy-paste) in the MIVA project chat after a test call.
