"""LLM tool-calling accuracy and latency on scripted appointment scenarios.

Backends:
  hf      - Hugging Face transformers on the local GPU (Colab/Kaggle T4).
  openai  - any OpenAI-compatible server (vLLM, llama.cpp server on a laptop).

Usage:
  python -m miva_bench.llm_eval --backend hf --model Qwen/Qwen3-4B-Instruct-2507 --out results/llm
  python -m miva_bench.llm_eval --backend openai --base-url http://127.0.0.1:8080/v1 --model local --out results/llm
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import statistics
import threading
import time
from pathlib import Path

from . import env_info
from .dates import add_date_list
from .llm_scoring import score_turn, summarize

DATA = Path(__file__).resolve().parent.parent / "data"

# The scenarios assume this "today"; it must match the date written in SYSTEM_PROMPT.
PROMPT_TODAY = dt.date(2026, 12, 15)

SYSTEM_PROMPT = """You are "Asha", the AI phone assistant of City Care Clinic, Indore. You are an AI, not a human, and you say so if asked.
Today is Tuesday, 15 December 2026. Clinic hours: Mon-Sat 09:00-19:00.
Speak in the caller's language: Hindi (Devanagari), English, or Hinglish (Roman script). Keep replies short (1-2 sentences) because they will be spoken on a phone call.

Rules:
- Never say an appointment is booked, cancelled or changed until a TOOL_RESULT confirms it. Read back the booking ID from the result.
- To book you need doctor, date, time, patient name and 10-digit phone number. Ask for anything missing.
- Never give medical advice or medicine names. For emergencies tell the caller to dial 108 or 112 and transfer to a human.
- Use dates as YYYY-MM-DD and times as HH:MM (24h).

Tools:
- search_doctors(specialty?, name?, date?)
- get_slots(doctor_id, date)
- book_appointment(doctor_id, date, time, patient_name, phone)
- reschedule_appointment(booking_id, new_date, new_time)
- cancel_appointment(booking_id)
- transfer_to_human(reason)
- end_call(reason)

Tool results arrive as user messages starting with TOOL_RESULT.
Reply with exactly one JSON object and nothing else:
{"say": "<text to speak>", "action": null}
or
{"say": "<short filler to speak while waiting>", "action": {"tool": "<tool name>", "args": {...}}}"""


def load_scenarios(path: Path | None = None) -> list[dict]:
    return json.loads((path or DATA / "llm_scenarios.json").read_text(encoding="utf-8"))


class HFBackend:
    def __init__(self, model_id: str, dtype: str = "auto", max_new_tokens: int = 200):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.torch = torch
        self.tok = AutoTokenizer.from_pretrained(model_id)
        torch_dtype = torch.float16 if dtype == "auto" and torch.cuda.is_available() else "auto"
        self.model = AutoModelForCausalLM.from_pretrained(model_id, torch_dtype=torch_dtype, device_map="auto")
        self.max_new_tokens = max_new_tokens

    def generate(self, messages: list[dict]) -> tuple[str, float, float, int]:
        from transformers import TextIteratorStreamer

        kwargs = {}
        try:  # Qwen3-style models: disable "thinking" so the reply starts immediately.
            prompt = self.tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        except TypeError:
            prompt = self.tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.tok(prompt, return_tensors="pt").to(self.model.device)
        streamer = TextIteratorStreamer(self.tok, skip_prompt=True, skip_special_tokens=True)
        kwargs.update(inputs, streamer=streamer, max_new_tokens=self.max_new_tokens, do_sample=False)
        t0 = time.perf_counter()
        th = threading.Thread(target=self.model.generate, kwargs=kwargs)
        th.start()
        ttft, chunks = None, []
        for piece in streamer:
            if ttft is None and piece:
                ttft = time.perf_counter() - t0
            chunks.append(piece)
        th.join()
        total = time.perf_counter() - t0
        text = "".join(chunks)
        return text, ttft or total, total, len(self.tok(text)["input_ids"])


class OpenAIBackend:
    def __init__(self, base_url: str, model: str, api_key: str = "none", max_new_tokens: int = 200):
        from openai import OpenAI

        self.client = OpenAI(base_url=base_url, api_key=api_key)
        self.model, self.max_new_tokens = model, max_new_tokens

    def generate(self, messages: list[dict]) -> tuple[str, float, float, int]:
        t0 = time.perf_counter()
        stream = self.client.chat.completions.create(model=self.model, messages=messages, temperature=0,
                                                     max_tokens=self.max_new_tokens, stream=True)
        ttft, chunks = None, []
        for ev in stream:
            delta = ev.choices[0].delta.content if ev.choices else None
            if delta:
                if ttft is None:
                    ttft = time.perf_counter() - t0
                chunks.append(delta)
        total = time.perf_counter() - t0
        return "".join(chunks), ttft or total, total, len(chunks)


def run(backend, scenarios: list[dict], out_dir: Path, label: str, system_prompt: str = SYSTEM_PROMPT) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    backend.generate([{"role": "system", "content": system_prompt}, {"role": "user", "content": "नमस्ते"}])  # warm-up, not scored
    for sc in scenarios:
        msgs = [{"role": "system", "content": system_prompt}] + sc["messages"]
        text, ttft, total, ntok = backend.generate(msgs)
        r = score_turn(text, sc["expect"], sc["messages"])
        r.update(id=sc["id"], lang=sc["lang"], ttft_s=round(ttft, 3), total_s=round(total, 3), out_tokens=ntok, raw=text)
        rows.append(r)
        print(f"{'PASS' if r['pass'] else 'FAIL'}  {sc['id']:<32} ttft={ttft:.2f}s  tool={r['called_tool']}")
    summary = summarize(rows)
    ttfts = sorted(r["ttft_s"] for r in rows)
    summary.update(
        label=label,
        date_list=system_prompt != SYSTEM_PROMPT,
        ttft_p50_s=statistics.median(ttfts),
        ttft_p95_s=ttfts[min(len(ttfts) - 1, int(0.95 * len(ttfts)))],
        note="Single request at a time on this GPU. Accuracy is meaningful; latency is NOT production concurrency.",
        env=env_info.collect(),
    )
    with open(out_dir / f"{label}_turns.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (out_dir / f"{label}_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backend", choices=["hf", "openai"], default="hf")
    ap.add_argument("--model", required=True)
    ap.add_argument("--base-url", default="http://127.0.0.1:8080/v1")
    ap.add_argument("--out", default="results/llm")
    ap.add_argument("--label", default=None, help="file prefix; defaults to the model name")
    ap.add_argument("--only", nargs="*", help="scenario ids to run")
    ap.add_argument("--scenarios", type=Path, default=None, help="scenario file; default data/llm_scenarios.json")
    ap.add_argument("--date-list", action="store_true", help="add upcoming dates, computed in code, to the prompt")
    a = ap.parse_args(argv)
    sc = load_scenarios(a.scenarios)
    if a.only:
        sc = [s for s in sc if s["id"] in set(a.only)]
    be = HFBackend(a.model) if a.backend == "hf" else OpenAIBackend(a.base_url, a.model)
    label = a.label or a.model.replace("/", "__")
    prompt = add_date_list(SYSTEM_PROMPT, PROMPT_TODAY) if a.date_list else SYSTEM_PROMPT
    s = run(be, sc, Path(a.out), label, prompt)
    print(json.dumps({k: v for k, v in s.items() if k != "env"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
