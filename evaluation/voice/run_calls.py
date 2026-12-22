"""Plays synthetic callers into the gateway's browser voice call in real time; checks the result.

  python evaluation/voice/run_calls.py --audio AUDIO_DIR --label NAME --llm-log FILE --out DIR
      --db postgresql://... [--only hi1 en1]

The caller waits for the agent to finish speaking, answers the question that was asked, and
refuses a read-back with a wrong doctor, date, time or phone number.
The database is wiped before every call.
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import re
import statistics as st
import time
import unicodedata
from pathlib import Path
from typing import Any

import asyncpg
import numpy as np
import soundfile as sf
import websockets
from calls import CALLS, HELDOUT, TODAY, clips, style

from miva_mock_backend.seed import DOCTORS
from miva_orchestrator import phrases as P

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
FRAME = 320  # 20 ms at 16 kHz
THINK_S = 0.5  # pause between the agent's last word and the caller's answer
MAX_TURNS = 16
MAX_REPEATS = 3  # the caller hangs up instead of saying the same thing a fourth time
# Agent question -> which clip answers it. The question nearest the end of the reply wins.
ANSWERS = {
    "ask_need": "need",
    "ask_doctor": "need",
    "no_doctor": "need",
    "pick_doctor": "need",
    "ask_date": "date",
    "ask_which_week": "date",
    "ask_day_in_week": "date",
    "no_slots": "date",
    "suggest_date": "date",
    "no_dates": "date",
    "past_or_far": "date",
    "offer_slots": "time",
    "offer_near": "time",
    "ask_name": "name",
    "ask_name_rel": "name",
    "verify_name": "name",
    "ask_phone": "phone",
    "bad_phone": "phone",
    "verify_phone": "phone",
    "confirm_booking": "confirm",
    "what_to_change": "change",
    "unconfirmed": "yes",
    "transfer_offer": "staff",
    "anything_else": "done",
}


def norm(s: str) -> str:
    s = "".join(c if c.isalnum() or unicodedata.category(c)[0] == "M" else " " for c in s.lower())
    return " ".join(s.replace("़", "").split())


def dist(a: Any, b: Any) -> int:
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1]


def question(text: str) -> str:
    best = (-1, "need")
    for key, clip in ANSWERS.items():
        for template in P.T[key]:
            fixed = max((x.strip() for x in re.split(r"\{\w+\}", template)), key=len)
            pos = text.rfind(fixed)
            if pos >= 0 and pos + len(fixed) > best[0]:
                best = (pos + len(fixed), clip)
    return best[1]


def wrong_fields(call: tuple, text: str) -> list[str]:
    doc = next(d for d in DOCTORS if d["tenant_id"] == "medivault-demo" and d["id"] == call[3])
    day = dt.date.fromisoformat(call[4][:10])
    clock = dt.time.fromisoformat(call[4][11:])
    checks = {
        "need": [doc["name_hi"], doc["name"]],
        "date": [P.fmt_date(day, x, TODAY) for x in ("hi", "en")],
        "time": [P.fmt_time(clock, x) for x in ("hi", "en")],
        "phone": [P.fmt_phone(call[6])],
    }
    return [k for k, ok in checks.items() if not any(o in text for o in ok)]


async def run_call(call: tuple, a: argparse.Namespace, con: asyncpg.Connection) -> dict[str, Any]:
    await con.execute(
        "TRUNCATE appointments, slot_holds, idempotency_keys, waitlist, "
        "notification_outbox, audit_log, doctor_leaves"
    )
    texts = clips(call)
    audio = {k: sf.read(Path(a.audio) / f"{call[0]}_{k}.wav", dtype="float32")[0] for k in texts}
    rng = np.random.default_rng(1)
    said: list[dict[str, Any]] = []
    log: list[tuple[str, str]] = []
    state: dict[str, Any] = {
        "play_until": 0.0,
        "audio_at": None,
        "text": None,
        "ended": False,
        "summary": None,
        "last_audio": 0.0,
    }

    async def listen(ws: Any) -> None:
        async for m in ws:
            now = time.perf_counter()
            if isinstance(m, bytes):
                state["audio_at"] = state["audio_at"] or now
                state["last_audio"] = now
                state["play_until"] = max(state["play_until"], now) + len(m) / 32000
                continue
            e = json.loads(m)
            if e["type"] in ("agent", "caller"):
                log.append((e["type"], e["text"]))
            if e["type"] == "agent":
                state["text"] = e["text"]
            elif e["type"] in ("hangup", "transfer"):
                state["ended"] = True
                log.append((e["type"], ""))
            elif e["type"] == "summary":
                state["summary"], state["ended"] = e, True

    uri = f"ws://127.0.0.1:8000/v1/browser-call?key=dev-console-key&lang={call[1]}"
    fails, gave_up, name_seen, stuck_on = 0, False, None, None
    async with websockets.connect(uri, max_size=None) as ws:
        reader = asyncio.create_task(listen(ws))
        clip, pos, deadline = None, 0, time.perf_counter() + 30
        t = time.perf_counter()
        while not state["ended"]:
            frame = rng.normal(0, 0.0005, FRAME).astype(np.float32)  # quiet line
            now = time.perf_counter()
            if clip is not None:
                part = clip[pos : pos + FRAME]
                frame[: len(part)] += part
                pos += FRAME
                if pos >= len(clip):
                    clip = None
                    said[-1]["end"] = now
                    deadline = now + 30
            elif (
                state["text"]
                and state["audio_at"]
                and now > state["play_until"] + THINK_S
                and now > state["last_audio"] + 1.0
            ):
                text = state["text"]
                if said:
                    said[-1]["gap_ms"] = (state["audio_at"] - said[-1]["end"]) * 1000
                key = question(text)
                if key == "confirm":
                    bad = wrong_fields(call, text)
                    name_seen = text
                    key = "no" if bad else "yes"
                    fails += bool(bad)
                    state["bad"] = bad
                elif key == "change":
                    key = (state.get("bad") or ["need"])[0]
                same = [s["clip"] for s in said[-MAX_REPEATS:]] == [key] * MAX_REPEATS
                if key == "staff" or same or fails > 2 or len(said) >= MAX_TURNS:
                    stuck_on = said[-1]["clip"]
                    gave_up = True
                    break
                said.append({"clip": key, "asked": text})
                clip, pos = audio[key], 0
                state.update(text=None, audio_at=None)
            elif now > deadline:  # nothing heard back: say it again
                if len(said) >= MAX_TURNS or not said:
                    gave_up = True
                    break
                said[-1]["no_reply"] = True
                said.append({"clip": said[-1]["clip"], "asked": "(silence)"})
                clip, pos = audio[said[-1]["clip"]], 0
            pcm = (np.clip(frame, -1, 1) * 32767).astype("<i2").tobytes()
            try:
                await ws.send(pcm)
            except websockets.ConnectionClosed:
                break
            t += FRAME / 16000
            await asyncio.sleep(max(0.0, t - time.perf_counter()))
        if said and "gap_ms" not in said[-1] and state["audio_at"] and "end" in said[-1]:
            said[-1]["gap_ms"] = (state["audio_at"] - said[-1]["end"]) * 1000
        await ws.close()
        await asyncio.gather(reader, return_exceptions=True)
    rows = await con.fetch("SELECT * FROM appointments WHERE status='booked'")
    booked = [{k: str(v) for k, v in dict(r).items()} for r in rows]
    return {
        "id": call[0],
        "style": style(call[0]),
        "said": said,
        "log": log,
        "gave_up": gave_up,
        "stuck_on": stuck_on,
        "rejected_readbacks": fails,
        "readback": name_seen,
        "rows": booked,
        "summary": state["summary"],
    }


def judge(call: tuple, r: dict[str, Any]) -> None:
    start = dt.datetime.fromisoformat(call[4]).replace(tzinfo=IST)
    ok = False
    for row in r["rows"]:
        at = dt.datetime.fromisoformat(row["start_at"])
        at = at.replace(tzinfo=IST) if at.tzinfo is None else at
        ok = row["doctor_id"] == call[3] and at == start and row["phone"][-10:] == call[6]
        r["name_cer"] = dist(norm(row["patient_name"]), norm(call[5])) / len(norm(call[5]))
    r["booked"] = bool(r["rows"])
    r["correct"] = ok and len(r["rows"]) == 1  # doctor, date, time and phone; name scored apart
    r["wrong_booking"] = r["booked"] and not r["correct"]
    # Pair each clip with what the STT heard, in order; turns with no transcript stay unpaired.
    heard = [x for k, x in r["log"] if k == "caller"]
    spoken = [s for s in r["said"] if "end" in s]
    r["paired"] = len(heard) == len(spoken)
    refs = clips(call)
    r["stt"] = []
    if r["paired"]:
        for s, h in zip(spoken, heard, strict=True):
            ref = norm(refs[s["clip"]][1])
            hyp = norm(h)
            r["stt"].append(
                {
                    "clip": s["clip"],
                    "ref": ref,
                    "hyp": hyp,
                    "words": len(ref.split()),
                    "word_err": dist(ref.split(), hyp.split()),
                    "chars": len(ref),
                    "char_err": dist(ref, hyp),
                }
            )


def spread(x: list[float]) -> dict[str, float] | None:
    if not x:
        return None
    x = sorted(x)
    p95 = x[min(len(x) - 1, int(0.95 * len(x)))]
    return {"n": len(x), "median": round(st.median(x)), "p95": round(p95), "max": round(x[-1])}


def summarise(res: list[dict[str, Any]], llm: list[dict[str, Any]]) -> dict[str, Any]:
    turns = [t for x in llm if x["kind"] == "session" for t in x["metrics"]["turns"]]
    calls_llm = [x for x in llm if x["kind"] == "llm"]
    out: dict[str, Any] = {
        "calls": len(res),
        "correct": sum(r["correct"] for r in res),
        "wrong_bookings": sum(r["wrong_booking"] for r in res),
        "stuck_on": {r["id"]: r["stuck_on"] for r in res if r["gave_up"]},
        "by_style": {},
        "ms": {
            k: spread([t[k] for t in turns])
            for k in ("stt_ms", "workflow_ms", "tts_first_chunk_ms", "eot_to_first_audio_ms")
        },
        "llm_ms_answered": spread([x["ms"] for x in calls_llm if not x["error"]]),
        "llm_calls": len(calls_llm),
        "llm_errors": sum(bool(x["error"]) for x in calls_llm),
        "caller_heard_gap_ms": spread(
            [s["gap_ms"] for r in res for s in r["said"] if "gap_ms" in s]
        ),
        "devices": [x for x in llm if x["kind"] == "device"],
    }
    for name in ("Hindi", "English", "Hinglish"):
        rs = [r for r in res if r["style"] == name]
        s = [x for r in rs for x in r["stt"]]
        if rs:
            out["by_style"][name] = {
                "correct": f"{sum(r['correct'] for r in rs)}/{len(rs)}",
                "wer": round(sum(x["word_err"] for x in s) / max(1, sum(x["words"] for x in s)), 3),
                "cer": round(sum(x["char_err"] for x in s) / max(1, sum(x["chars"] for x in s)), 3),
                "stt_turns": len(s),
            }
    return out


async def main() -> None:
    ap = argparse.ArgumentParser()
    for x in ("audio", "label", "llm-log", "out", "db"):
        ap.add_argument(f"--{x}", required=True)
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    if dt.datetime.now(IST).date() != TODAY:
        raise SystemExit(f"calls.py assumes today is {TODAY}; update its dates first")
    con = await asyncpg.connect(a.db)
    res = []
    for call in CALLS + HELDOUT:
        if a.only and call[0] not in a.only:
            continue
        r = await run_call(call, a, con)
        judge(call, r)
        res.append(r)
        outcome = (r["summary"] or {}).get("outcome")
        print(
            f"{a.label} {r['id']}: correct={r['correct']} outcome={outcome} "
            f"turns={len(r['said'])} rejected={r['rejected_readbacks']} stuck_on={r['stuck_on']}",
            flush=True,
        )
    await con.close()
    await asyncio.sleep(1)  # let the gateway write the last session line
    log = Path(a.llm_log)
    llm = [json.loads(x) for x in log.read_text("utf-8").splitlines()] if log.exists() else []
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    s = {"label": a.label, **summarise(res, llm)}
    (out / f"{a.label}_calls.json").write_text(
        json.dumps({"calls": res, "llm": llm}, ensure_ascii=False, indent=1), "utf-8"
    )
    (out / f"{a.label}_summary.json").write_text(
        json.dumps(s, ensure_ascii=False, indent=1), "utf-8"
    )
    print("SUMMARY " + json.dumps(s, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
