# Third-party notices

MIVA includes or depends on the third-party components below. Each entry records the licence
and any attribution duty. Models and datasets are audited in `research/LICENSE_AUDIT.md`
before they are listed here.

## Runtime dependencies

Direct dependencies (pinned in `pyproject.toml`, full tree in `uv.lock`):

| Component | Version | Licence | Use |
|---|---|---|---|
| FastAPI | 0.168.4 | MIT | Gateway and mock backend HTTP APIs |
| Starlette (via FastAPI) | 1.11.2 | BSD-3-Clause | ASGI framework |
| Pydantic / pydantic-core | 2.14.4 / 2.50.5 | MIT | Config and request validation |
| uvicorn | 0.58.0 | BSD-3-Clause | ASGI server |
| httpx / httpcore | 0.29.0 / 1.0.9 | BSD-3-Clause | HTTP client |
| asyncpg | 0.32.0 | Apache-2.0 | PostgreSQL driver |
| NumPy | 2.5.5 | BSD-3-Clause (bundled parts: 0BSD, MIT, Zlib, CC0-1.0) | Audio processing |

Transitive: anyio (MIT), h11 (MIT), idna (BSD-3-Clause), certifi (MPL-2.0, unmodified data
file), click (BSD-3-Clause), typing-extensions (PSF-2.0), annotated-types (MIT),
annotated-doc (MIT), typing-inspection (MIT), opentelemetry-api (Apache-2.0).

Voice runtimes installed only on GPU hosts (`services/workers/requirements-voice.txt`):
kokoro-onnx 0.6.1 (MIT per its repository; to be confirmed in `research/LICENSE_AUDIT.md`),
onnxruntime-gpu (MIT). Model weights are covered in `research/LICENSE_AUDIT.md`.

## Development and CI tooling (not distributed)

| Component | Version | Licence | Use |
|---|---|---|---|
| Ruff | 0.17.7 | MIT | Linting and formatting |
| pytest | 9.2.0 | MIT | Tests |
| pytest-asyncio | 1.5.0 | Apache-2.0 | Async tests |
| mypy | 2.4.1 | MIT | Type checking |
| uv | 0.11.32 | MIT or Apache-2.0 | Python environment and lockfile |
| actions/checkout | v7.0.1 (SHA pinned) | MIT | CI |
| astral-sh/setup-uv | v10.4.2 (SHA pinned) | MIT | CI |

## Container images for local development (not distributed)

| Image | Licence |
|---|---|
| postgres:17-alpine | PostgreSQL Licence |
| valkey/valkey:8-alpine | BSD-3-Clause |

## Models and datasets

None yet. Nothing is added here until it passes the commercial-resale licence gate.

## Agent playbooks

The playbooks in `.agents/skills/` were written for this repository. No third-party skills or
instruction files are included.
