# Runbook (draft)

How to run MIVA's healthcare agent today. Mock backend only; no real patient data.

## 1. Local text test call (no GPU)

```bash
make install
make up                          # PostgreSQL + Valkey (docker compose)
make mock-backend                # mock appointment API on :8100 (seeds synthetic data)
make gateway                     # gateway on :8000, in another terminal
```

Open <http://localhost:8000/test-client>, keep the console key `dev-console-key`, and press
**Start text call**. Type as the caller, for example `kal subah 11 baje dil ke doctor`.

## 2. Tests and the scenario suites

```bash
# Needs a PostgreSQL database the tests may wipe:
export MIVA_TEST_DATABASE_URL=postgresql://miva:miva@localhost:5432/miva_test
make check                       # lint, types, all tests, hygiene
make scenarios                   # JSON report for the three scenario suites
```

Without `MIVA_TEST_DATABASE_URL` the database tests are skipped locally. CI sets it and fails
if PostgreSQL is missing.

## 3. Voice test call on a GPU machine (owner's laptop or a GPU host)

1. Install the voice runtimes: `uv pip install -r services/workers/requirements-voice.txt`
   (install torch for your CUDA first).
2. Download model files outside the repository (weights never go in Git):
   IndicConformer-600M multilingual (download with `local_dir`), Kokoro `kokoro-v1.0.onnx` and
   `voices-v1.0.bin`. The benchmark kit (research/benchmarks, PR 3) already fetches and checks
   these.
3. Optional LLM extractor: start `llama-server` with Gemma 4 12B QAT Q4 (or Qwen3-8B Q4_K_M) on
   port 8080.
4. Start the gateway with:

```bash
MIVA_STT=indicconformer MIVA_INDICCONFORMER_DIR=/path/to/indic-conformer \
MIVA_TTS=kokoro MIVA_KOKORO_MODEL=/path/kokoro-v1.0.onnx MIVA_KOKORO_VOICES=/path/voices-v1.0.bin \
MIVA_LLM_URL=http://127.0.0.1:8080 make gateway
```

5. Open `/test-client`, press **Start voice call**, allow the microphone. The call summary at
   the end includes per-turn timings (`stt_ms`, `tts_first_chunk_ms`, `eot_to_first_audio_ms`).
   Read `services/orchestrator/miva_orchestrator/voice/session.py` for what each number covers.

## 4. Telephony (after B2 is approved)

- Plivo: set the number's answer URL to `https://<gateway>/telephony/plivo/answer` and
  `MIVA_PUBLIC_WSS_BASE=wss://<gateway>`.
- Exotel: add a Voicebot applet pointing at `wss://<gateway>/telephony/exotel/stream?sample-rate=16000`.
- Hang-up and warm transfer need the provider's REST credentials (hooks in `miva_telephony`).

## 5. Production guard rails already enforced

- `MIVA_ENV=production` refuses the dev console key and the mock backend's dev token.
- The mock backend refuses to start when `MIVA_ENV=production`.
- Recordings stay off unless a tenant enables them with a caller notice.

## 6. Incidents (to be completed with monitoring in P7)

- Backend down: the agent tells callers it cannot confirm, retries with the same key, then
  transfers to staff. Check the appointment API and the circuit breaker logs.
- Emergency transfers: every transfer carries a summary; review flagged calls daily in the pilot.
