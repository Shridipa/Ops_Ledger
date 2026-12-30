import uuid,time,json
from datetime import datetime, timezone
from .db import connect,audit,AS_OF
from .gateway import Gateway
from .rules import evaluate
class Executor:
 def __init__(self,chaos=False):self.chaos=chaos
 def _finish_success(self,c,action,q,o,key):
  prior=c.execute("SELECT id FROM refunds WHERE order_id=? OR idempotency_key=?",(o["id"],key)).fetchone()
  rid=prior["id"] if prior else str(uuid.uuid4())
  if not prior:c.execute("INSERT INTO refunds VALUES(?,?,?,?,?,?)",(rid,o["id"],q["amount_paise"],key,"REFUNDED",datetime.now(timezone.utc).isoformat()))
  c.execute("UPDATE orders SET status='REFUNDED' WHERE id=?",(o["id"],));c.execute("UPDATE actions SET status='REFUNDED',result=? WHERE id=?",(json.dumps({"refund_id":rid}),action));audit(c,action,"REFUNDED",{"refund_id":rid});c.commit();return {"status":"REFUNDED","refund_id":rid,"amount_paise":q["amount_paise"]}
 def _compensate(self,c,action,o,reason):
  try:c.execute("UPDATE shipments SET status='SHIPPED' WHERE order_id=?",(o["id"],));c.execute("UPDATE actions SET status='COMPENSATED',result=? WHERE id=?",(json.dumps({"reason":reason}),action));audit(c,action,"COMPENSATED_SHIPMENT_REINSTATED");c.commit();return {"status":"COMPENSATED","reason":reason}
  except Exception as exc:
   c.rollback();c.execute("UPDATE actions SET status='ESCALATED',result=? WHERE id=?",(json.dumps({"reason":"Shipment reinstatement failed: "+str(exc)}),action));c.execute("INSERT INTO tickets(order_id,reason,status) VALUES(?,?,?)",(o["id"],"Shipment reinstatement failed","OPEN"));audit(c,action,"ESCALATED_REINSTATE_FAILED");c.commit();return {"status":"ESCALATED","reason":"Shipment reinstatement failed"}
 def approve(self,action_id):
  c=connect();c.execute("BEGIN IMMEDIATE");row=c.execute("SELECT * FROM actions WHERE id=?",(action_id,)).fetchone()
  if not row:c.close();return {"status":"NOT_FOUND"}
  if row["status"]!="PENDING":c.commit();c.close();return {"status":row["status"],"result":row["result"]}
  changed=c.execute("UPDATE actions SET status='EXECUTING' WHERE id=? AND status='PENDING'",(action_id,)).rowcount
  if not changed:c.commit();c.close();return {"status":"ALREADY_CLAIMED"}
  q=c.execute("SELECT * FROM quotes WHERE id=?",(row["quote_id"],)).fetchone()
  if not q:
   c.execute("UPDATE actions SET status='ESCALATED' WHERE id=?",(action_id,));audit(c,action_id,"ESCALATED_MISSING_DATA");c.commit();c.close();return {"status":"ESCALATED","reason":"Order or quote missing"}
  o=c.execute("SELECT o.*,a.tier,a.region,(SELECT COUNT(*) FROM refunds r JOIN orders z ON z.id=r.order_id WHERE z.account_id=o.account_id AND date(r.created_at) >= date(?, '-90 days') AND date(r.created_at) <= date(?)) prior_refunds_90d FROM orders o JOIN accounts a ON a.id=o.account_id WHERE o.id=?",(AS_OF.isoformat(),AS_OF.isoformat(),q["order_id"])).fetchone();key=row["idempotency_key"]
  if not o:c.execute("UPDATE actions SET status='ESCALATED' WHERE id=?",(action_id,));audit(c,action_id,"ESCALATED_MISSING_DATA");c.commit();c.close();return {"status":"ESCALATED","reason":"Order or quote missing"}
  decision=evaluate(dict(o),q["reason"],AS_OF)
  if not decision.eligible or decision.amount_paise!=q["amount_paise"]:c.execute("UPDATE actions SET status='CANCELLED',result=? WHERE id=?",(json.dumps({"reason":"Eligibility changed before approval"}),action_id));audit(c,action_id,"CANCELLED_RECHECK_FAILED");c.commit();c.close();return {"status":"CANCELLED","reason":"Eligibility changed; request a new quote"}
  audit(c,action_id,"CLAIMED",{"key":key});c.commit()
  c.execute("UPDATE shipments SET status='CANCELLED' WHERE order_id=?",(o["id"],));audit(c,action_id,"SHIPMENT_CANCELLED");c.commit();gateway=Gateway(c);result=None
  for attempt,delay in enumerate((0,0.5,1),1):
   if delay:time.sleep(delay)
   try:result=gateway.refund(o["id"],q["amount_paise"],key,self.chaos);break
   except TimeoutError:audit(c,action_id,"GATEWAY_TIMEOUT_STATUS_CHECK");c.commit();result=gateway.status(key)
   except RuntimeError as exc:audit(c,action_id,"GATEWAY_RETRY",{"attempt":attempt,"error":str(exc)});c.commit();continue
   if result=="SUCCEEDED":break
   if result!="NOT_FOUND":break
  if result=="SUCCEEDED":out=self._finish_success(c,action_id,q,o,key);c.close();return out
  if result=="NOT_FOUND":out=self._compensate(c,action_id,o,"Gateway confirmed no refund; shipment reinstated");c.close();return out
  c.execute("UPDATE actions SET status='ESCALATED',result=? WHERE id=?",(json.dumps({"reason":"Gateway status uncertain"}),action_id));c.execute("INSERT INTO tickets(order_id,reason,status) VALUES(?,?,?)",(o["id"],"Gateway status uncertain","OPEN"));audit(c,action_id,"ESCALATED_UNKNOWN");c.commit();c.close();return {"status":"ESCALATED","reason":"Gateway status could not be confirmed; shipment remains cancelled"}
 def reconcile_startup(self):
  c=connect();rows=c.execute("SELECT a.*,q.order_id,q.amount_paise FROM actions a JOIN quotes q ON q.id=a.quote_id WHERE a.status='EXECUTING'").fetchall();results=[]
  for row in rows:
   key=row["idempotency_key"];status=Gateway(c).status(key);o=c.execute("SELECT * FROM orders WHERE id=?",(row["order_id"],)).fetchone();q=c.execute("SELECT * FROM quotes WHERE id=?",(row["quote_id"],)).fetchone()
   if status=="SUCCEEDED":results.append(self._finish_success(c,row["id"],q,o,key))
   elif status=="NOT_FOUND":results.append(self._compensate(c,row["id"],o,"Startup reconciliation: gateway confirms no refund; shipment reinstated"))
   else:c.execute("UPDATE actions SET status='ESCALATED' WHERE id=?",(row["id"],));c.execute("INSERT INTO tickets(order_id,reason,status) VALUES(?,?,?)",(row["order_id"],"Startup reconciliation uncertain","OPEN"));audit(c,row["id"],"STARTUP_ESCALATED");c.commit();results.append({"status":"ESCALATED"})
  c.close();return results
