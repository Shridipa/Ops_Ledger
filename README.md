# OpsLedger

Policy-grounded order support and approval-gated refund demo built with FastAPI, Pydantic, SQLite, hybrid BM25 + local vector retrieval, a six-call Gemini/Groq tool loop, deterministic refund rules, and a single-file browser UI.

## Run locally

```bash
python -m venv .venv
. .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. Run unit tests with `python -m pytest -q` and all 15 deterministic acceptance evaluations with `python -m evals.run`.

## Configure model providers

Copy `.env.example` to `.env`. Set `GEMINI_API_KEY` for the configured Gemini generation model and optionally `GROQ_API_KEY` for Groq backup. The app tries Gemini first, falls back to Groq on provider errors, and uses a labelled deterministic fallback when both are unavailable. Never commit API keys. Check actual model availability and quota in the provider console before deployment.

## Policy retrieval and the offline fallback

- Policy sections are indexed with BM25 keyword retrieval and a local FastEmbed vector model (`BAAI/bge-small-en-v1.5`); reciprocal-rank fusion combines both rankings.
- The embedding model is downloaded and cached on first semantic search. It does not fine-tune on policy files and does not need an API key. Updating a policy Markdown file automatically changes the indexed text on the next app start.
- If the local model cannot download or load, the system degrades to expanded BM25 keyword search. Set `OPSLEDGER_SEMANTIC_SEARCH=0` to force this no-model mode.
- The semantic model retrieves evidence only. It never decides refund eligibility, calculates amounts, approves actions, or executes payments.
- Refund eligibility and amounts remain deterministic Python rules in integer paise. Human approval remains mandatory before the fake gateway executes.

The local embedding model may require an internet connection on its first run so FastEmbed can download its model files. After it is cached, semantic retrieval runs locally. The first semantic search can therefore take longer than later searches.

## Architecture and safety

- The generation model interprets requests and words responses. Python rules alone determine eligibility and refund amount in integer paise.
- The model tool loop is capped at six calls per user turn. Tools are policy search, order lookup, eligibility check, pending refund proposal, and escalation logging.
- The model cannot supply an amount, percentage, approval flag, or idempotency key. A proposal is not a payment; only the separate approval endpoint executes it.
- On approval, SQLite atomically claims PENDING. Eligibility and amount are rechecked. Shipment is cancelled before the fake gateway call.
- The gateway uses one server-generated idempotency key. Unique database constraints enforce one refund per order and one gateway ledger entry per key.
- A timeout is unknown, not failure: check the same key, then retry with the same key if absent. A confirmed no-refund result reinstates the shipment and records COMPENSATED. An uncertain status is ESCALATED.
- On startup, EXECUTING actions are reconciled against gateway status. Audit entries record claim, cancellation, retry, success, compensation and escalation.
- Customer notes are untrusted data. They are excluded from the system prompt and do not affect rules. Escalation tickets are logging records and do not require approval.
- One full refund per order; partial refunds are not supported.

## Policy precedence and demo data

Fraud hold overrides refund paths. Then order state and the 30-day refund window are checked. Defective items and Enterprise accounts waive restocking fees. For Standard non-defective returns after day 14, delivery date selects the fee: 15% before 1 October 2026, 10% from that date. After day 30, warranty supports repair/replacement, not refund. A completed refund blocks any second refund.

Ten Markdown policy files cover refund, shipping, fraud, warranty, regional exceptions, account tier, cancellation, damaged goods, payments, and the dated addendum. Thirty synthetic orders cover tiers, regions, defects and date boundaries, including seeded injection notes and chaos fixtures ORD-9001 and ORD-9002. Set `AS_OF_DATE` to freeze the policy clock.

## Tests and evaluation

GitHub Actions runs pytest and the 15-case deterministic suite on every push and pull request. Evaluation groups are conflicting policy, multi-step memory, chaos/idempotency, unanswerable requests, and prompt-injection attacks. These are offline deterministic evaluations; model quality and live provider latency are not claimed by the offline score.

## Deployment

A Render Docker service definition is included. Create a Render Web Service from this repository, configure the environment variables in `.env.example`, and check both the public URL and `/healthz` in a private browser window. Render free disk may reset after restart; demo data reseeds. The fake payment gateway is not a real payment integration. Production needs PostgreSQL, authenticated access, a real gateway with reconciliation, rate limiting, and monitoring.

Use synthetic data only. Free model tiers may use prompts for training. This demo must not be used to move real money.
