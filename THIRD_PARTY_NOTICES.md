# Third-party notices

MIVA includes or depends on the third-party components below. Each entry records the licence
and any attribution duty. Models and datasets are audited in `research/LICENSE_AUDIT.md`
before they are listed here.

## Runtime dependencies

None yet.

## Development and CI tooling (not distributed)

| Component | Version | Licence | Use |
|---|---|---|---|
| Ruff | 0.17.7 | MIT | Linting and formatting |
| pytest | 9.2.0 | MIT | Tests |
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
