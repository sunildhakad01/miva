# MIVA

**MediVault Intelligent Voice Assistant**: a multi-tenant, self-hosted, India-first voice AI
agent platform, sold to Indian businesses per minute. Organisations run inbound and outbound
phone calls in Hindi, English and Hinglish, with more Indian languages behind evaluation gates.

Healthcare appointment management is the first vertical and reference deployment, with
MediVault Technologies Pvt. Ltd. as tenant #1. The platform itself is general: any organisation
configures its own agent, voice, script, tools and phone numbers without code changes.

> **Status: Phase P0 (setup).** There is no voice pipeline, model or telephony integration yet.
> See [docs/PROJECT_STATE.md](docs/PROJECT_STATE.md) for what exists, what is measured and what
> is blocked.

## Design constraints, in priority order

1. Correctness of transactions. The backend is the source of truth; the agent never announces a
   booking, payment or cancellation until the authoritative system confirms it.
2. Cost per minute. Target price is ₹2 to ₹3 per minute all-in, so cost of goods must stay at or
   under about ₹1.20 per minute. These are targets, not measurements.
3. Latency (median end-of-turn to first audio under 1 s).
4. Voice quality.
5. Feature breadth.

Every call discloses that it is an AI assistant. Every model, dataset and library must pass a
commercial-resale licence gate.

## Repository layout

```text
.agents/skills/   reviewed engineering playbooks for coding agents
apps/             console, admin, web-test-client
services/         gateway, orchestrator, workers/{stt,llm,tts}, control-plane, campaigns, post-call
verticals/        healthcare pack (templates, tool schemas, mock backend, eval scenarios)
integrations/     medivault, telephony, crm, whatsapp, google_drive
packages/         schemas, security, observability, common (miva_common)
models/           serving configs and manifests (no weights in Git)
training/ evaluation/ research/ docs/ scripts/ tests/ infrastructure/
```

Each directory has a README stating its purpose and status.

## Getting started

Requirements: [uv](https://docs.astral.sh/uv/), Docker with Compose, GNU Make.

```bash
cp .env.example .env      # local, non-secret defaults
make install              # Python 3.12 toolchain from uv.lock
make check                # lint, typecheck, tests, repository hygiene (same as CI)
make up                   # PostgreSQL and Redis for local development
```

## Project documents

| Document | Purpose |
|---|---|
| [docs/PROJECT_STATE.md](docs/PROJECT_STATE.md) | What exists, measured results, blockers |
| [docs/DEVELOPMENT_PLAN.md](docs/DEVELOPMENT_PLAN.md) | Phases P0 to P9 and exit gates |
| [docs/NEXT_STEPS.md](docs/NEXT_STEPS.md) | The immediate queue |
| [docs/ARCHITECTURE_DECISIONS.md](docs/ARCHITECTURE_DECISIONS.md) | Decision records |
| [docs/EXPERIMENT_LOG.md](docs/EXPERIMENT_LOG.md) | Every benchmark and experiment, with raw results |
| [AGENTS.md](AGENTS.md) | Rules for coding agents working in this repo |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Workflow, branches, tests |
| [SECURITY.md](SECURITY.md) | Reporting vulnerabilities, data handling |

## Licence

Proprietary. Copyright © 2026 MediVault Technologies Pvt. Ltd. All rights reserved.
Third-party components are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
