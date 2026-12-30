# OpsLedger

A deterministic, approval-gated order refund assistant. The language model may interpret requests and propose a refund, but Python code owns eligibility, refund amounts, approval, idempotency, and all writes.

## Status

Initial project scaffold. See the architecture and build roadmap supplied with this project for the complete requirements.

## Run locally

```bash
python -m venv .venv
. .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. `/healthz` is available for health checks.

## Safety assumptions

- One full refund per order; no partial refunds.
- The model never supplies a refund amount, percentage, approval flag, or idempotency key.
- Refund execution occurs only after an explicit approval click.
- Customer notes are untrusted data and are never policy or system instructions.
- Escalation tickets are audit/logging records and do not require approval.
- SQLite is seeded on startup. Render free disk is ephemeral; demo data reseeds after restart. Production should use PostgreSQL.

## Configuration

Copy `.env.example` to `.env`. Set `AS_OF_DATE` to a fixed date for deterministic tests. Add a Gemini API key; Groq can be configured as backup. If providers are unavailable, a clearly labelled keyword fallback keeps preset flows usable.

## Known limits

The included payment gateway is a deterministic fake. This is a demonstration system, not a production payment integration. Use synthetic customer/order data only.
