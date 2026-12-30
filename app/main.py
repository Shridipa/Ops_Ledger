import uuid, json
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .db import init_db, connect
from .agent import chat
from .executor import Executor

ROOT = Path(__file__).resolve().parent.parent
app = FastAPI(title="OpsLedger", version="1.1.0")

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str | None = None
    chaos: bool = False

class ApprovalRequest(BaseModel):
    chaos: bool = False
    session_id: str | None = None

@app.on_event("startup")
def startup():
    init_db()
    Executor().reconcile_startup()

@app.get("/healthz")
def health():
    return {"status": "ok"}

@app.get("/", response_class=HTMLResponse)
def index():
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    return HTMLResponse(html, headers={"Content-Type": "text/html; charset=utf-8"})

app.mount("/assets", StaticFiles(directory=str(ROOT / "static" / "assets"), check_dir=False), name="assets")

@app.post("/chat")
def chat_route(req: ChatRequest):
    return chat(req.message, req.session_id or str(uuid.uuid4()), req.chaos)

def audit_events(action_id):
    c = connect()
    rows = c.execute("SELECT event, details, created_at FROM audit_log WHERE action_id=? ORDER BY id", (action_id,)).fetchall()
    c.close()
    events = []
    for row in rows:
        try: details = json.loads(row["details"] or "{}")
        except (TypeError, ValueError): details = {"raw": row["details"]}
        events.append({"type": "audit", "event": row["event"], "details": details, "created_at": row["created_at"]})
    return events

@app.post("/actions/{action_id}/approve")
def approve(action_id: str, chaos: bool = False):
    result = Executor(chaos).approve(action_id)
    events = audit_events(action_id)
    result.update({"trace": events, "chaos_mode": chaos, "retry_count": sum(e["event"] == "GATEWAY_RETRY" for e in events)})
    return result

@app.get("/api/state")
def state():
    c = connect()
    orders = [dict(x) for x in c.execute("SELECT o.id AS order_id,a.name AS customer,a.tier,o.price_paise AS amount_paise,o.status FROM orders o JOIN accounts a ON a.id=o.account_id ORDER BY o.id")]
    refunds = [dict(x) for x in c.execute("SELECT order_id,amount_paise,status AS state FROM refunds ORDER BY created_at DESC")]
    steps = [dict(x) for x in c.execute("SELECT event,action_id,details,created_at FROM audit_log ORDER BY id DESC LIMIT 40")]
    c.close()
    return {"orders": orders, "refunds": refunds, "steps": steps}

@app.post("/api/chat")
def api_chat(req: ChatRequest):
    result = chat(req.message, req.session_id or str(uuid.uuid4()), req.chaos)
    proposal = None
    action_id = (result.get("action") or {}).get("action_id")
    if action_id:
        c = connect()
        row = c.execute("SELECT q.order_id,q.reason,q.amount_paise,q.sections,o.price_paise FROM actions a JOIN quotes q ON q.id=a.quote_id JOIN orders o ON o.id=q.order_id WHERE a.id=?", (action_id,)).fetchone()
        c.close()
        if row:
            fee = max(0, row["price_paise"] - row["amount_paise"])
            sections = json.loads(row["sections"] or "[]") if isinstance(row["sections"], str) else row["sections"]
            proposal = {"action_id": action_id, "order_id": row["order_id"], "reason": row["reason"],
                        "total_paise": row["amount_paise"], "citations": result.get("citations") or sections,
                        "lines": [{"label": "Item price", "amount_paise": row["price_paise"]},
                                  {"label": "Restocking fee", "amount_paise": fee}]}
    return {**result, "proposal": proposal, "steps": result.get("trace", [])}

def clear_session_pending_action(session_id, action_id):
    if not session_id:
        return
    c = connect()
    row = c.execute("SELECT state FROM sessions WHERE id=?", (session_id,)).fetchone()
    if row:
        try:
            state = json.loads(row["state"] or "{}")
        except (TypeError, ValueError):
            state = {}
        if state.get("pending_action") == action_id:
            state["pending_action"] = None
            c.execute("UPDATE sessions SET state=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                      (json.dumps(state), session_id))
            c.commit()
    c.close()


@app.post("/api/actions/{action_id}/approve")
def api_approve(action_id: str, req: ApprovalRequest):
    result = approve(action_id, req.chaos)
    if result.get("status") in {"REFUNDED", "COMPENSATED", "ESCALATED", "CANCELLED"}:
        clear_session_pending_action(req.session_id, action_id)
    status = result.get("status", "UNKNOWN")
    words = {"REFUNDED": "Refund sent successfully. The refund is recorded in the ledger.",
             "COMPENSATED": "The gateway confirmed no refund was sent. The shipment was safely reinstated.",
             "ESCALATED": "The gateway result could not be confirmed. No further refund attempt was made; this has been sent to a person.",
             "CANCELLED": "The order changed before approval. No refund was sent. Check eligibility and create a new proposal."}
    return {"reply": words.get(status, f"Approval result: {status}. Check the activity log and refund history."),
            "proposal": None, "result": status.title(), "steps": result.get("trace", []),
            "retry_count": result.get("retry_count", 0), "chaos_mode": req.chaos, "reason": result.get("reason")}

@app.post("/api/reset")
def reset():
    c = connect()
    c.executescript("DELETE FROM gateway_attempts; DELETE FROM sessions; DELETE FROM refunds; DELETE FROM actions; DELETE FROM quotes; DELETE FROM gateway_ledger; DELETE FROM audit_log; DELETE FROM tickets; UPDATE orders SET status='DELIVERED'; UPDATE shipments SET status='SHIPPED';")
    c.commit(); c.close()
    return {"status": "reset"}
