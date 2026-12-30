# OpsLedger

Approval-gated order refund assistant scaffold: FastAPI, Pydantic, SQLite, BM25 Markdown retrieval, deterministic refund rules, fake gateway and single-file browser UI.

## Run locally

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. Run `pytest -q` and `python -m evals.run`.

## Safety and assumptions

- Python rules own eligibility and integer-paise calculations. Refunds are proposed as pending actions and execute only after approval.
- Atomic PENDING claim, server-generated idempotency key, unique refund per order, and unique gateway key prevent duplicate refunds.
- Timeout is unknown, not failed: check the same key before retry. If status remains uncertain, escalate. If gateway confirms no refund, reinstate shipment and mark COMPENSATED.
- One full refund per order; no partial refunds. Customer notes are untrusted and never influence eligibility. Escalation tickets are logging records and require no approval.
- Thirty synthetic orders seed at startup. Set AS_OF_DATE to freeze the policy clock. SQLite demo data may reset on Render free restarts; production should use PostgreSQL.
- Delivery date chooses fee version: 15% before 1 Oct 2026, 10% from that date. Defective and Enterprise orders waive fees. After day 30, warranty supports repair/replacement, not refund.

## Implementation status

The current chat router is a deterministic keyword fallback and the UI labels it. Gemini/Groq credentials are documented but provider integration and the full six-call model tool loop are not implemented. The answer checker is a basic citation helper, not yet enforced end-to-end. The evaluation harness is a smoke test, not all 15 acceptance cases. Stale-action cancellation on changed order/reason also remains to be completed. Do not present these as finished features.

## Deployment

A Render Docker service definition is included. Create a Render Web Service from this repository, configure environment variables from `.env.example`, and never commit secrets. The fake gateway is for demonstration only. Add auth, production database, real gateway reconciliation, rate limits and monitoring before production. Use synthetic data only.
