---
name: data-and-secrets-hygiene
description: What may and may not enter Git, logs and test data. Use whenever you handle credentials, audio, personal data, model weights or customer data.
---

# Data and secrets hygiene

## Never commit

- Secrets: API keys, tokens, passwords, private keys, service-account files, `.env` files.
- Model weights, checkpoints, adapters, engines.
- Real patient or customer data, phone numbers, names, call transcripts.
- Call recordings or any audio of a real person.
- Large datasets (store in object storage; track with manifests and checksums).

`make hygiene` and CI block many of these by file type, `.env` name, private-key content and size.
That is a safety net, not permission: you are responsible for what you stage.

## Secrets

- Read from environment variables or the secrets manager; document the variable name in
  `.env.example` with a placeholder, never a real value.
- Per-tenant secrets are stored encrypted and scoped to the tenant; never log them.
- If a secret is committed: tell the owner immediately so it can be rotated. Removing it from the
  latest commit does not un-leak it.

## Personal data in code and tests

- Test data is synthetic. Use obviously fake names and reserved or clearly fake phone numbers.
- Logs and analytics go through PII redaction. DEBUG logging is refused in production.
- Recordings are off by default and need tenant configuration plus caller notice.
- Never train on customer calls unless the customer opted in by contract and data is de-identified.
