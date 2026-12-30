import uuid,sqlite3,json
from pathlib import Path
from fastapi import FastAPI,HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from .db import init_db,connect
from .agent import chat
from .executor import Executor
app=FastAPI(title="OpsLedger",version="1.0.0")
class ChatRequest(BaseModel):message:str=Field(min_length=1,max_length=2000);session_id:str|None=None;chaos:bool=False
@app.on_event("startup")
def startup():
 init_db()
 Executor().reconcile_startup()
@app.get("/healthz")
def health():return {"status":"ok"}
@app.get("/",response_class=HTMLResponse)
def index():
    html=(Path(__file__).resolve().parent.parent/"static/index.html").read_text(encoding="utf-8")
    return HTMLResponse(content=html,headers={"Content-Type":"text/html; charset=utf-8"})
@app.post("/chat")
def chat_route(req:ChatRequest):return chat(req.message,req.session_id or str(uuid.uuid4()),req.chaos)
@app.post("/actions/{action_id}/approve")
def approve(action_id:str,chaos:bool=False):
    result=Executor(chaos).approve(action_id)
    c=connect()
    rows=c.execute("SELECT event,details,created_at FROM audit_log WHERE action_id=? ORDER BY id",(action_id,)).fetchall()
    c.close()
    events=[]
    for row in rows:
        try:details=json.loads(row["details"] or "{}")
        except (TypeError,ValueError):details={"raw":row["details"]}
        events.append({"type":"audit","event":row["event"],"details":details,"created_at":row["created_at"]})
    retries=sum(1 for event in events if event["event"]=="GATEWAY_RETRY")
    result["trace"]=events
    result["chaos_mode"]=chaos
    result["retry_count"]=retries
    return result
@app.get("/api/orders")
def orders():
 c=connect(); rows=[dict(x) for x in c.execute("SELECT o.id,o.product,o.status,o.delivery_date,o.defective,a.tier FROM orders o JOIN accounts a ON a.id=o.account_id ORDER BY o.id")];c.close();return rows
@app.get("/api/refunds")
def refunds():
 c=connect();rows=[dict(x) for x in c.execute("SELECT * FROM refunds ORDER BY created_at DESC")];c.close();return rows
@app.get("/api/audit")
def audit():
 c=connect();rows=[dict(x) for x in c.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT 100")];c.close();return rows
@app.post("/api/reset")
def reset():
 c=connect();c.executescript("DELETE FROM gateway_attempts;DELETE FROM sessions;DELETE FROM refunds;DELETE FROM actions;DELETE FROM quotes;DELETE FROM gateway_ledger;DELETE FROM audit_log;DELETE FROM tickets;UPDATE orders SET status='DELIVERED';UPDATE shipments SET status='SHIPPED';");c.commit();c.close();return {"status":"reset"}
