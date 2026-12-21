"""One local Hindi/Hinglish test call on your own laptop (push-to-talk).

Pipeline:  microphone -> STT -> LLM (llama.cpp server) -> mock clinic tools -> TTS -> speakers
It prints how long each stage takes. Fits a 6 GB NVIDIA GPU with the defaults.

This is a development tool. Its timings are for one call on a laptop GPU and say nothing about
how many calls a production GPU can handle.

Usage (after following laptop/README.md):
  python laptop/local_voice_loop.py                      # whisper STT + kokoro TTS
  python laptop/local_voice_loop.py --stt indicconformer --tts parler
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from miva_bench.dates import add_date_list  # noqa: E402
from miva_bench.llm_eval import PROMPT_TODAY, SYSTEM_PROMPT, OpenAIBackend  # noqa: E402
from miva_bench.llm_scoring import extract_json  # noqa: E402
from miva_bench.mock_clinic import MockClinic  # noqa: E402

GREETING = "नमस्ते, मैं आशा हूँ, सिटी केयर क्लिनिक की एआई सहायक। मैं आपकी कैसे मदद कर सकती हूँ?"
MAX_TOOL_HOPS = 3


def record_push_to_talk(sr: int = 16000) -> np.ndarray:
    import sounddevice as sd

    input("\n[Press Enter and speak; press Enter again to stop] ")
    chunks = []
    with sd.InputStream(samplerate=sr, channels=1, dtype="float32", callback=lambda d, *_: chunks.append(d.copy())):
        input()
    return np.concatenate(chunks)[:, 0] if chunks else np.zeros(1, dtype=np.float32)


def play(wav: np.ndarray, sr: int):
    import sounddevice as sd

    sd.play(wav, sr)
    sd.wait()


def make_stt(name: str):
    from miva_bench import stt_eval

    if name == "indicconformer":
        return stt_eval.IndicConformer("ctc")
    # Whisper via transformers on your installed (CUDA-matched) PyTorch; ~1.6 GB VRAM in fp16.
    return stt_eval.WhisperHF("openai/whisper-large-v3-turbo")


def make_tts(name: str):
    from miva_bench import tts_eval

    return tts_eval.Parler("Divya") if name == "parler" else tts_eval.Kokoro("hf_alpha")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stt", choices=["whisper", "indicconformer"], default="whisper")
    ap.add_argument("--tts", choices=["kokoro", "parler"], default="kokoro")
    ap.add_argument("--llm-url", default="http://127.0.0.1:8080/v1")
    ap.add_argument("--llm-model", default="local")
    a = ap.parse_args(argv)

    print("Loading models (first run downloads them)...")
    stt, tts = make_stt(a.stt), make_tts(a.tts)
    llm = OpenAIBackend(a.llm_url, a.llm_model)
    clinic = MockClinic()
    messages = [{"role": "system", "content": add_date_list(SYSTEM_PROMPT, PROMPT_TODAY)}]

    print(f"\nASHA: {GREETING}")
    play(tts(GREETING), tts.sr)
    messages.append({"role": "assistant", "content": json.dumps({"say": GREETING, "action": None}, ensure_ascii=False)})

    while True:
        audio = record_push_to_talk()
        t0 = time.perf_counter()
        text = stt(audio).strip()
        t_stt = time.perf_counter() - t0
        print(f"YOU : {text}   (stt {t_stt:.2f}s)")
        if not text:
            continue
        messages.append({"role": "user", "content": text})

        for _hop in range(MAX_TOOL_HOPS + 1):
            raw, ttft, t_llm, _ = llm.generate(messages)
            reply = extract_json(raw) or {"say": "माफ़ कीजिए, एक बार फिर से बताइए?", "action": None}
            messages.append({"role": "assistant", "content": json.dumps(reply, ensure_ascii=False)})
            say, action = reply.get("say") or "", reply.get("action")
            t1 = time.perf_counter()
            wav = tts(say) if say else None
            t_tts = time.perf_counter() - t1
            print(f"ASHA: {say}   (llm first token {ttft:.2f}s, llm total {t_llm:.2f}s, tts {t_tts:.2f}s)")
            if wav is not None:
                play(wav, tts.sr)
            if not isinstance(action, dict) or not action.get("tool"):
                break
            result = clinic.call(action["tool"], action.get("args") or {})
            print(f"      [tool {action['tool']} -> {json.dumps(result, ensure_ascii=False)}]")
            messages.append({"role": "user", "content": "TOOL_RESULT " + json.dumps(result, ensure_ascii=False)})
            if action["tool"] in ("end_call", "transfer_to_human"):
                print("Call ended.")
                return


if __name__ == "__main__":
    main()
