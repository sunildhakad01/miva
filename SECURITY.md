# Security policy

## Reporting a vulnerability

Do not open a public issue. Report privately to MediVault Technologies through GitHub's
private vulnerability reporting for this repository (Security tab, "Report a vulnerability").
Include steps to reproduce and the impact you observed. We aim to acknowledge reports within
3 business days.

## Supported versions

MIVA is pre-release. Only the `main` branch receives fixes.

## Baseline controls (targets for the platform; status tracked in docs/PROJECT_STATE.md)

- TLS for every network hop; encryption at rest for databases and object storage.
- Secrets in a secrets manager, never in Git, images or logs. `.env` files are ignored and CI
  blocks them.
- Strict tenant isolation of data, configuration, numbers, knowledge bases, logs and billing,
  with automated isolation tests.
- RBAC, audit logs and rate limiting on every API.
- OWASP Top 10 and OWASP Top 10 for LLM Applications: prompt injection (including through caller
  speech), tool abuse, data exfiltration. Tools run with least privilege and allow-lists.
- PII redaction in logs and analytics. DEBUG logging is refused in production.
- Call recordings off by default; enabled only by tenant configuration with caller notice,
  configurable retention and secure deletion.
- India-region deployment option for all customer data and inference.
- No training on customer calls unless the customer opted in by contract and the data is
  de-identified.

## Data that must never enter this repository

Secrets and credentials, model weights, real patient or customer data, call recordings or any
audio of real people. `scripts/check_repo_hygiene.py` blocks common cases in CI; reviewers are
still responsible for the rest.

## Compliance

Technical controls are documented separately from legal compliance (DPDP Act 2023 and Rules,
TRAI commercial communication rules, sector rules). A legal review is required before commercial
launch.
