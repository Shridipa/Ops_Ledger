import uuid,time,json
from datetime import datetime
from .db import connect,audit
from .gateway import Gateway
class Executor:
 def __init__(self,chaos=False): self.chaos=chaos
 def approve(self,action_id):
  c=connect(); row=c.execute("SELECT * FROM actions WHERE id=?",(action_id,)).fetchone()
  if not row: c.close(); return {"status":"NOT_FOUND"}
  if row["status"]!="PENDING": c.close(); return {"status":row["status"],"result":row["result"]}
  changed=c.execute("UPDATE actions SET status='EXECUTING' WHERE id=? AND status='PENDING'",(action_id,)).rowcount
  if not changed: c.commit(); c.close(); return {"status":"ALREADY_CLAIMED"}
  q=c.execute("SELECT * FROM quotes WHERE id=?",(row["quote_id"],)).fetchone(); o=c.execute("SELECT * FROM orders WHERE id=?",(q["order_id"],)).fetchone(); key=row["idempotency_key"]
  audit(c,action_id,"CLAIMED",{"key":key}); c.commit(); audit(c,action_id,"EXECUTION_STARTED")
  # Cancel shipment before payment call. Gateway status is checked before any retry after uncertainty.
  c.execute("UPDATE shipments SET status='CANCELLED' WHERE order_id=?",(o["id"],)); audit(c,action_id,"SHIPMENT_CANCELLED"); c.commit()
  gateway=Gateway(c); result=None
  for delay in (0,0.5,1):
   if delay: time.sleep(delay)
   try: result=gateway.refund(o["id"],q["amount_paise"],key,self.chaos); break
   except TimeoutError:
    audit(c,action_id,"GATEWAY_TIMEOUT_STATUS_CHECK"); c.commit(); result=gateway.status(key)
    if result=="SUCCEEDED":break
    if result=="NOT_FOUND": continue
    break
   except RuntimeError as e:
    audit(c,action_id,"GATEWAY_RETRY",{"error":str(e)}); c.commit(); continue
  if result=="SUCCEEDED":
   rid=str(uuid.uuid4()); c.execute("INSERT OR IGNORE INTO refunds VALUES(?,?,?,?,?,?)",(rid,o["id"],q["amount_paise"],key,"REFUNDED",datetime.utcnow().isoformat())); c.execute("UPDATE orders SET status='REFUNDED' WHERE id=?",(o["id"],)); c.execute("UPDATE actions SET status='REFUNDED',result=? WHERE id=?",(json.dumps({"refund_id":rid}),action_id)); audit(c,action_id,"REFUNDED"); c.commit(); c.close(); return {"status":"REFUNDED","refund_id":rid,"amount_paise":q["amount_paise"]}
  # Unknown status is never treated as failure; do not risk a duplicate payment.
  if result not in ("NOT_FOUND",None):
   c.execute("UPDATE actions SET status='ESCALATED',result=? WHERE id=?",(json.dumps({"reason":"Gateway status uncertain"}),action_id)); c.execute("INSERT INTO tickets(order_id,reason,status) VALUES(?,?,?)",(o["id"],"Gateway status uncertain","OPEN")); audit(c,action_id,"ESCALATED_UNKNOWN"); c.commit(); c.close(); return {"status":"ESCALATED","reason":"Gateway status could not be confirmed; shipment remains cancelled"}
  c.execute("UPDATE shipments SET status='SHIPPED' WHERE order_id=?",(o["id"],)); c.execute("UPDATE actions SET status='COMPENSATED',result=? WHERE id=?",(json.dumps({"reason":"Gateway confirmed no refund"}),action_id)); c.execute("INSERT INTO tickets(order_id,reason,status) VALUES(?,?,?)",(o["id"],"Refund failed; shipment reinstated","CLOSED")); audit(c,action_id,"COMPENSATED_SHIPMENT_REINSTATED"); c.commit(); c.close(); return {"status":"COMPENSATED","reason":"Gateway confirmed no refund; shipment reinstated"}
