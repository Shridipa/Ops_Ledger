# OpsLedger

**Live demo:** https://ops-ledger.onrender.com  
**Source:** https://github.com/Shridipa/Ops_Ledger

Policy-grounded order support and approval-gated refund demo built with FastAPI, Pydantic, SQLite, hybrid BM25 + local vector retrieval, a Gemini/Groq tool loop, deterministic refund rules, and a React + Vite frontend.

> This is a synthetic-data demonstration. Refunds use a fake gateway and do not move real money. The Render free service may sleep after inactivity; the first request can take longer while it wakes.

## Run locally

Start the FastAPI backend in one terminal:

```powershell
.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

In a second terminal, build or run the React frontend:

```powershell
cd frontend
npm install
npm run build
```

The production build writes the compiled React app to `static/`, which FastAPI serves at http://127.0.0.1:8000. For frontend hot reload instead, run `npm run dev` in `frontend` and open the Vite URL it prints; `/api` requests are proxied to FastAPI on port 8000.

Run backend tests with `python -m pytest -q` and deterministic acceptance evaluations with `python -m evals.run`. CI also runs the Vite production build.

## Evaluation results

The offline deterministic acceptance suite currently contains 15 cases across five groups:

| Evaluation group | Passed | Result |
|---|---:|---:|
| Conflicting policy | 3/3 | 100% |
| Multi-step memory | 3/3 | 100% |
| Chaos and idempotency | 3/3 | 100% |
| Unanswerable requests | 3/3 | 100% |
| Adversarial inputs | 3/3 | 100% |
| **Total** | **15/15** | **100%** |

These are deterministic offline checks; they do not claim to measure live Gemini/Groq quality or production payment-provider behavior. The unit-test suite has also passed locally (37 tests), and the GitHub Actions workflow for the main deployment commit completed successfully.

## Frontend integration

The React source lives in `frontend/src`. All browser API calls are centralised in `frontend/src/api.js`. FastAPI exposes the UI adapter endpoints `/api/state`, `/api/chat`, `/api/actions/{action_id}/approve`, and `/api/reset`, while preserving the original backend chat and approval endpoints. Amounts and eligibility remain backend-owned; the frontend only formats integer paise returned by the API.

The Docker build uses Node 20 to compile Vite assets, then copies the built static app into the Python runtime image. No separate frontend hosting service is required.

## Configure model providers

Copy `.env.example` to `.env`. Set `GEMINI_API_KEY` for the configured Gemini generation model and optionally `GROQ_API_KEY` for Groq backup. The app tries Gemini first, falls back to Groq on provider errors, and uses a labelled deterministic fallback when both are unavailable. Never commit API keys.

## Policy retrieval and the offline fallback

- Policy sections are indexed with BM25 keyword retrieval and a local FastEmbed vector model (`BAAI/bge-small-en-v1.5`); reciprocal-rank fusion combines both rankings.
- The embedding model is not fine-tuned on policy files. It retrieves evidence only; Python rules determine eligibility and refund amounts.
- If the local model cannot download or load, the system degrades to expanded BM25 keyword search. Set `OPSLEDGER_SEMANTIC_SEARCH=0` to force this no-model mode.

## Architecture and safety

- Refund eligibility and amounts remain deterministic Python rules in integer paise. Human approval is mandatory before the fake gateway executes.
- The model cannot supply an amount, approval flag, or idempotency key. A proposal is not a payment.
- On approval, SQLite atomically claims PENDING, rechecks eligibility and amount, and uses one server-generated idempotency key.
- A timeout is unknown, not failure: query the same key. A confirmed no-refund result reinstates the shipment and records COMPENSATED. An uncertain status is escalated.
- Customer notes are untrusted data and do not affect refund rules. One full refund per order; partial refunds are not supported.

## Engineering failure analysis

The following two development issues were reproduced and addressed. The first is covered by the deterministic acceptance runner; the second is covered by a focused retrieval regression test.

1. **Stale order context in multi-turn chat.**
   - **Observed failure:** A new request could inherit an order or pending proposal from an earlier turn. Changing the order or the refund reason also needed to invalidate the earlier pending proposal so it could not be approved against stale context.
   - **Regression coverage:** The `multi_step_memory` acceptance group includes `order ID turn 2`, `reason changes`, and `switch order`. The latter two verify that the old action is marked `CANCELLED` and that a distinct action is created for the new request.
   - **Fix:** In `app/agent.py`, the chat router extracts explicit order IDs, only inherits the current order for clearly worded follow-ups, and calls `cancel_pending()` when the order or reason changes. General policy questions are routed to policy evidence rather than silently reusing the last order.
   - **Verification:** These three acceptance cases passed in the 15-case offline evaluation run.

2. **Noisy semantic retrieval.**
   - **Observed failure:** Dense retrieval could rank semantically similar but operationally irrelevant sections. For example, payment-failure content could appear among the results for a warranty question, weakening the evidence returned to the answer path.
   - **Regression coverage:** `tests/test_retrieval.py::test_semantic_noise_is_filtered_from_warranty_query` injects deliberately high semantic scores across sections and verifies that the irrelevant `CN §3 Failed refund` section is filtered while warranty evidence remains. This is a unit regression test, not one of the 15 acceptance-runner cases.
   - **Fix:** In `app/retrieval.py`, semantic-only candidates are filtered using lexical overlap with the query, common domain synonyms are expanded, and BM25 keyword matches remain available. If the local embedding model is unavailable, retrieval degrades to BM25.
   - **Verification:** The focused retrieval regression test passed as part of the 37-test pytest suite.

The checks above document the observed failure modes, their corresponding regression coverage, and the implemented fixes. The 15-case acceptance runner and the pytest suite are separate checks and are reported separately.

## Policy precedence and demo data

Ten Markdown policy files are intended to cover refund, shipping, fraud, warranty, regional exceptions, account tier, cancellation, damaged goods, payments, and the dated addendum. Thirty synthetic orders include seeded injection notes and chaos fixtures ORD-9001 and ORD-9002. Set `AS_OF_DATE` to freeze the policy clock.

## Deployment

The public Render deployment is https://ops-ledger.onrender.com. A Render Docker service definition is included. The Dockerfile builds the React frontend before starting FastAPI; the configured health check is `/healthz`. Configure the environment variables in `.env.example` in the Render dashboard, keeping provider keys secret.

Render free disk may reset after restart; demo data reseeds. The free service may spin down after inactivity. The fake gateway is not a real payment integration. Production needs PostgreSQL, authenticated access, a real gateway with reconciliation, rate limiting, and monitoring.

Use synthetic data only. This demo must not be used to move real money.
