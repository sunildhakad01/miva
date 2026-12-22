"""Speaks the caller's lines with Indic Parler-TTS (Apache-2.0).

Parler is a different engine from MIVA's own Kokoro voice, so MIVA never hears its own voice.

Run in the Parler environment of the benchmark kit (PR 3):
  .venv-parler/Scripts/python evaluation/voice/make_caller_audio.py OUT_DIR
Writes 16 kHz mono WAV files outside Git. Existing files are kept.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
import torchaudio.functional as F
from calls import CALLS, HELDOUT, clips
from parler_tts import ParlerTTSForConditionalGeneration
from transformers import AutoTokenizer, set_seed

ID = "ai4bharat/indic-parler-tts"
REV = "660bc53c64ae83150613264111708a0465211237"

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
model = ParlerTTSForConditionalGeneration.from_pretrained(ID, revision=REV).to("cuda")
tok = AutoTokenizer.from_pretrained(ID, revision=REV)
dtok = AutoTokenizer.from_pretrained(model.config.text_encoder._name_or_path)
for call in CALLS + HELDOUT:
    desc = (
        f"{call[2]} speaks in a clear and moderately paced voice, "
        "with very clear audio and no background noise."
    )
    d = dtok(desc, return_tensors="pt").to("cuda")
    for name, (text, _ref) in clips(call).items():
        path = out / f"{call[0]}_{name}.wav"
        if path.exists():
            continue
        t0 = time.perf_counter()
        set_seed(7)
        p = tok(text, return_tensors="pt").to("cuda")
        with torch.inference_mode():
            g = model.generate(
                input_ids=d.input_ids,
                attention_mask=d.attention_mask,
                prompt_input_ids=p.input_ids,
                prompt_attention_mask=p.attention_mask,
            )
        wav = F.resample(g.float().cpu().reshape(1, -1), model.config.sampling_rate, 16000)[
            0
        ].numpy()
        loud = np.flatnonzero(np.abs(wav) > 0.02)
        if len(loud) == 0:
            print(f"SILENT {path.name}", flush=True)
            continue
        wav = wav[
            max(0, loud[0] - 800) : loud[-1] + 800
        ]  # trim silence so timing starts at the last word
        wav = wav * min(4.0, 0.5 / np.abs(wav).max())
        sf.write(path, wav, 16000)
        print(
            f"{path.name} {len(wav) / 16000:.2f}s made in {time.perf_counter() - t0:.1f}s",
            flush=True,
        )
print("DONE", flush=True)
