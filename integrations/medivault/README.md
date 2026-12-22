# integrations/medivault

`miva_medivault.client`: typed HTTP client for the appointment contract
(`verticals/healthcare/mock_backend/CONTRACT.md`), with timeouts, retries only for reads and
idempotent writes, and a circuit breaker.

Today it talks to the **mock** backend. A MediVault adapter will be added when API docs and
sandbox credentials are available (blocker B3); the agent will not need changes.
