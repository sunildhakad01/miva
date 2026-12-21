# services/gateway

`miva_gateway`: FastAPI app for test calls and media streams.

- `POST /v1/test-calls`, `POST /v1/test-calls/{id}/turns`: text test calls (no GPU).
- `GET /test-client`: browser test page (text mode, and voice mode when models are configured).
- `WS /v1/browser-call`: browser voice call, 16 kHz PCM16.
- `POST /telephony/plivo/answer`, `WS /telephony/plivo/stream`, `WS /telephony/exotel/stream`:
  carrier media streams (code ready; no live account yet, blocker B2).

Configuration: `MIVA_*` variables in `config.py` and `.env.example`. See `docs/RUNBOOK.md`.
