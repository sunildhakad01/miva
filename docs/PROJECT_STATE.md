# Project state

_Last updated: 2026-12-14 (P0 setup)._ Update after every milestone; see
`.agents/skills/state-files/`.

## Current phase

**P0. Setup** — in progress. Exit gate: CI green and this file exists.

| Gate item | Status |
|---|---|
| Repository skeleton (Section 12 layout, root docs, tooling) | Done on branch, not yet merged |
| State files in `docs/` | Done |
| Reviewed playbooks in `.agents/skills/` | Done |
| CI skeleton | Passes locally (`make check`, 22 tests). **Not yet run on GitHub**: push is blocked, see B0 |

## What exists

- Directory skeleton with a README per area stating purpose and status. No services yet.
- `packages/common/miva_common/settings.py`: environment settings with production safety checks
  (no dev secret, no DEBUG logging, recordings off by default, India data region by default).
- `scripts/check_repo_hygiene.py`: blocks model weights, audio, `.env` files, private keys and
  files over 5 MB. Runs in CI.
- `docker-compose.yml`: PostgreSQL 17 and Valkey 8 for local development.
- CI (`.github/workflows/ci.yml`): Ruff lint and format, mypy strict, pytest, hygiene check,
  compose validation. Actions pinned by commit SHA.

## Measured results

None. No benchmarks, latency, cost or quality numbers have been measured yet. Targets in the
master prompt (Sections 2 and 9) are targets, not results.

## Environment inspected on 2026-12-14

| Item | Finding |
|---|---|
| Repository | `sunildhakad01/miva` was empty (no commits). It is **public**; a commercial product likely wants it private. |
| Build environment | Ephemeral cloud container: 4 vCPU (Intel Xeon @ 2.30 GHz), 15 GB RAM, **no GPU**, Docker 29.9, Python 3.12/3.13, uv 0.11.32, Node 22. Suitable for CPU work, CI and mock mode only. |
| GPU compute | **None available.** All model benchmarks (P1), latency gates (P2) and calls-per-GPU measurements (P6) need a GPU. |
| Owner's own computer | Linked to the project but was not reachable during inspection; not assessed. |
| Network | Allow-listed egress (GitHub, PyPI, npm, Docker registries, major clouds). Hugging Face is not on the list, so model downloads from this container will need the allow-list widened. |

## Blockers needing the owner's authorisation or action

| # | Blocker | What it blocks | Needed from owner |
|---|---|---|---|
| B0 | **GitHub push access.** Push to the repo returns 403: the Claude GitHub App is not installed on `sunildhakad01/miva`. | Pushing this branch, opening the PR, running CI on GitHub | Connect GitHub at claude.ai/connect-github and install the Claude GitHub App on the repo |
| B1 | **GPU spend.** No GPU in the build environment. | P1 benchmarks on real hardware, P2 latency gate, P6 calls-per-GPU | Authorise a provider and a budget (e.g. hourly cap and monthly ceiling). Provider choice comes from the cost model in `research/UNIT_ECONOMICS.md`. |
| B2 | **Telephony account.** No Indian SIP/CPaaS account or numbers. | P4 real phone calls, telephony cost quotes | Authorise opening an account and renting test numbers; provider chosen by research |
| B3 | **MediVault API access.** No API docs or credentials. | Real backend integration in `integrations/medivault/` | API documentation, a sandbox base URL and credentials. Until then the healthcare pack uses a clearly labelled mock backend. |
| B4 | **Google Drive (or object storage) access.** | Storing checkpoints, datasets, benchmark outputs off the ephemeral container | A private folder and a service account, or an S3-compatible bucket |
| B5 | **Hugging Face access and egress.** Some candidate weights are gated; `huggingface.co` is not on this environment's network allow-list. | Downloading model weights for P1 | An HF token (read-only) and adding Hugging Face hosts to the environment allow-list, or running benchmarks on the GPU host instead |

Nothing that costs money has been provisioned.

## Known failures and gaps

- CI has not run on GitHub yet (B0).
- Container images in `docker-compose.yml` are pinned by major version, not digest.
- No secret scanner (e.g. gitleaks) in CI yet; the hygiene script only catches private-key blocks.

## Parallel work in this project

- Model, licence and competitor research: writes under `research/`.
- Unit-economics cost model: `research/UNIT_ECONOMICS.md` and `scripts/cost_model/`.
