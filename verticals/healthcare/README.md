# verticals/healthcare

Healthcare appointments pack (reference tenant: MediVault).

| Part | Where |
|---|---|
| Mock appointment backend (PostgreSQL, synthetic data, **not MediVault**) | `mock_backend/` and its [CONTRACT.md](mock_backend/CONTRACT.md) |
| Agent template (persona, greeting with AI disclosure, voice) | `templates/medivault-demo.agent.json` |
| Conversation workflow (book, reschedule, cancel, status, fees, timings) | `services/orchestrator/miva_orchestrator/workflow.py` |
| Evaluation scenarios | `evaluation/healthcare/` |

Seed data: one demo hospital tenant with five doctors (cardiology, dermatology, orthopedics,
general medicine, pediatrics; slot lengths 10-20 minutes; Mon-Sat 10:00-13:00 and 17:00-20:00;
Christmas and Republic Day holidays) and a second tenant used for isolation tests.
