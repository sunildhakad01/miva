# services/orchestrator

Per-call dialogue engine (`miva_orchestrator`).

- `workflow.py`: deterministic state machine for booking, reschedule, cancel, status and
  enquiries. Owns every transaction. Says "booked"/"moved"/"cancelled" only after the backend
  confirms; every reply passes `guards.check_reply`.
- `nlu.py`, `dates.py`, `text.py`: rule-based understanding of Hindi, English and Hinglish, with
  dates and times resolved in code ("kal", "parson", "agle somvar", "saade das baje").
- `llm_nlu.py`: optional LLM second opinion (Gemma 4 12B, Qwen3-8B backup) over an
  OpenAI-compatible endpoint. Only fills gaps, and only with grounded, closed-list values.
- `safety.py`: emergency, medical-advice and prompt-injection detection.
- `phrases.py`: every sentence the agent speaks, in Hindi (Devanagari) and English.
- `agent_config.py`: per-tenant agent config; refuses a greeting without AI disclosure.
- `voice/`: VAD and turn segmentation, model providers (IndicConformer, Kokoro), and the voice
  session with barge-in and per-stage timings.
- `scenario_runner.py`: scripted-call evaluation used by tests and `scripts/run_scenarios.py`.
